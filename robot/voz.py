"""Convierte el guion en audio con dos voces.

Primero intenta con Gemini (voces de Google). Si falla, usa voces de respaldo
gratuitas con acento uruguayo (edge-tts), así el episodio sale igual.
"""
import asyncio
import re
import subprocess
import tempfile
import time
import wave
from pathlib import Path

from . import config

FREQ = 24000  # Gemini devuelve PCM 16 bits mono a 24 kHz


def _bloques(lineas: list, max_palabras: int = 230) -> list[list]:
    """Divide el diálogo en tramos de ~1 minuto para no pasar límites de la API."""
    bloques, actual, cuenta = [], [], 0
    for l in lineas:
        n = len(l["texto"].split())
        if actual and cuenta + n > max_palabras:
            bloques.append(actual)
            actual, cuenta = [], 0
        actual.append(l)
        cuenta += n
    if actual:
        bloques.append(actual)
    return bloques


def _wav(pcm: bytes, ruta: Path, tasa: int = FREQ):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(tasa)
        w.writeframes(pcm)


def _tasa(mime: str) -> int:
    for parte in (mime or "").split(";"):
        if parte.strip().startswith("rate="):
            return int(parte.strip()[5:])
    return FREQ


def _pedir_audio(cliente, types, texto: str, speech_config) -> tuple[bytes, int]:
    resp = cliente.models.generate_content(
        model=config.MODELO_VOZ,
        contents=texto,
        config=types.GenerateContentConfig(response_modalities=["AUDIO"],
                                           speech_config=speech_config),
    )
    datos = resp.candidates[0].content.parts[0].inline_data
    return datos.data, _tasa(datos.mime_type)


def _gemini(lineas: list, carpeta: Path) -> list[Path]:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.GEMINI_API_KEY,
                           http_options=types.HttpOptions(api_version="v1beta"))

    def voz(nombre):
        return types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(
            voice_name=config.VOZ_GEMINI[nombre]))

    estilo = ("Hablá con acento porteño (rioplatense), con voseo y tono de podcast "
              "relajado: un noticiero matutino claro, ágil y cálido, con ritmo natural.")
    partes = []
    # 1) Diálogo completo con dos voces (lo ideal)
    try:
        multi = types.SpeechConfig(multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
            speaker_voice_configs=[types.SpeakerVoiceConfig(speaker=n, voice_config=voz(n))
                                   for n in config.VOZ_GEMINI]))
        for i, bloque in enumerate(_bloques(lineas)):
            texto = estilo + "\n\n" + "\n".join(f"{l['habla']}: {l['texto']}" for l in bloque)
            pcm, tasa = _pedir_audio(cliente, types, texto, multi)
            ruta = carpeta / f"g{i:02d}.wav"
            _wav(pcm, ruta, tasa)
            partes.append(ruta)
            print(f"  Voz Gemini (diálogo) tramo {i + 1}: ok")
        return partes
    except Exception as e:
        print(f"  ! Diálogo con dos voces no disponible: {e}")
    # 2) Línea por línea, cada una con la voz de su conductor
    partes = []
    for i, l in enumerate(lineas):
        for intento in range(3):
            try:
                pcm, tasa = _pedir_audio(cliente, types, estilo + "\n\n" + l["texto"],
                                         types.SpeechConfig(voice_config=voz(l["habla"])))
                break
            except Exception as e:
                print(f"  ! Voz Gemini línea {i + 1}, intento {intento + 1}: {e}")
                if intento == 2 or "INVALID_ARGUMENT" in str(e) or "NOT_FOUND" in str(e):
                    raise
                time.sleep(15 * (intento + 1))
        ruta = carpeta / f"l{i:03d}.wav"
        _wav(pcm, ruta, tasa)
        partes.append(ruta)
    print(f"  Voz Gemini (línea por línea): {len(partes)} líneas ok")
    return partes


def _respaldo(lineas: list, carpeta: Path) -> list[Path]:
    import edge_tts

    async def generar():
        rutas = []
        for i, l in enumerate(lineas):
            ruta = carpeta / f"e{i:03d}.mp3"
            texto = re.sub(r"<[^>]+>", "", l["texto"]).strip() or "..."
            await edge_tts.Communicate(
                texto, config.VOZ_RESPALDO[l["habla"]], rate="+5%"
            ).save(str(ruta))
            rutas.append(ruta)
        return rutas

    rutas = asyncio.run(generar())
    print(f"  Voz de respaldo: {len(rutas)} líneas")
    return rutas


def _unir(partes: list[Path], destino: Path, pausa: float):
    """Une los tramos con una pausa corta y exporta MP3 normalizado."""
    with tempfile.TemporaryDirectory() as tmp:
        silencio = Path(tmp) / "silencio.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"anullsrc=r={FREQ}:cl=mono", "-t", str(pausa), str(silencio)],
                       check=True)
        lista = Path(tmp) / "lista.txt"
        with open(lista, "w") as f:
            for i, p in enumerate(partes):
                # todo al mismo formato (WAV 24 kHz mono) para que se unan sin cortes
                pareja = Path(tmp) / f"n{i:03d}.wav"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(p),
                                "-ar", str(FREQ), "-ac", "1", str(pareja)], check=True)
                f.write(f"file '{pareja}'\nfile '{silencio}'\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(lista), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ar", "44100", "-ac", "1", "-b:a", "96k", str(destino)],
                       check=True)


def sintetizar(lineas: list, destino: Path) -> str:
    """Genera el MP3. Devuelve qué motor de voz se usó."""
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        if config.GEMINI_API_KEY:
            try:
                _unir(_gemini(lineas, carpeta), destino, pausa=0.35)
                return "gemini"
            except Exception as e:
                print(f"  ! Gemini no pudo generar la voz, uso respaldo: {e}")
        _unir(_respaldo(lineas, carpeta), destino, pausa=0.25)
        return "respaldo"


def duracion(ruta: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(ruta)], capture_output=True, text=True,
                       check=True)
    return float(r.stdout.strip())
