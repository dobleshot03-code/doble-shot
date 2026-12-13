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


def _bloques(lineas: list, max_palabras: int = 650) -> list[list]:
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


ESTILO_VOZ = ("Hablá con acento porteño (rioplatense), con voseo y tono de podcast relajado: "
              "un noticiero matutino claro, ágil y cálido, con ritmo natural.")


def _voz(nombre: str) -> dict:
    return {"prebuiltVoiceConfig": {"voiceName": config.VOZ_GEMINI[nombre]}}


def _pedir(cuerpo: dict) -> tuple[bytes, int]:
    """Llama a la API de Gemini (texto a voz). Reintenta si se pasa del límite por minuto."""
    import base64
    import requests

    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.MODELO_VOZ}:generateContent")
    for intento in range(5):
        r = requests.post(url, json=cuerpo, timeout=300,
                          headers={"x-goog-api-key": config.GEMINI_API_KEY})
        if r.status_code == 429:
            if "PerDay" in r.text or "per day" in r.text.lower():
                raise RuntimeError("Se terminó la cuota diaria gratis de voces de Gemini")
            if intento < 4:
                print(f"  ... límite por minuto de Gemini, espero ({intento + 1}/4)")
                time.sleep(65)
                continue
        if r.status_code == 400 and "systemInstruction" in cuerpo and intento < 4:
            cuerpo = {k: v for k, v in cuerpo.items() if k != "systemInstruction"}
            continue
        if not r.ok:
            raise RuntimeError(f"{r.status_code}: {r.text[:400]}")
        parte = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
        return base64.b64decode(parte["data"]), _tasa(parte.get("mimeType", ""))
    raise RuntimeError("Gemini no respondió después de varios intentos")


def _gemini(lineas: list, carpeta: Path) -> list[Path]:
    multi = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
        {"speaker": n, "voiceConfig": _voz(n)} for n in config.VOZ_GEMINI]}}
    partes = []
    for i, bloque in enumerate(_bloques(lineas)):
        cuerpo = {
            "systemInstruction": {"parts": [{"text": ESTILO_VOZ}]},
            "contents": [{"role": "user", "parts": [
                {"text": l["texto"], "speechMetadata": {"speaker": l["habla"]}}
                for l in bloque]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": multi},
        }
        pcm, tasa = _pedir(cuerpo)
        ruta = carpeta / f"g{i:02d}.wav"
        _wav(pcm, ruta, tasa)
        partes.append(ruta)
        print(f"  Voz Gemini tramo {i + 1}: ok")
        time.sleep(35)  # respetar el límite por minuto del nivel gratuito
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


def sintetizar(lineas: list, destino: Path, permitir_respaldo: bool = True) -> str:
    """Genera el MP3. Devuelve qué motor de voz se usó.

    Con permitir_respaldo=False (videos cortos) nunca usa la voz robótica: si Gemini
    no puede, lanza un error para que ese video se saltee.
    """
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        if config.GEMINI_API_KEY:
            try:
                _unir(_gemini(lineas, carpeta), destino, pausa=0.35)
                return "gemini"
            except Exception as e:
                if not permitir_respaldo:
                    raise RuntimeError(f"Sin voz natural disponible: {e}")
                print(f"  ! Gemini no pudo generar la voz, uso respaldo: {e}")
        _unir(_respaldo(lineas, carpeta), destino, pausa=0.25)
        return "respaldo"


def agregar_cortina(audio: Path, cortina: Path):
    """Si existe docs/cortina.mp3, la pone de intro (6 s) y de cierre (5 s) con fundidos."""
    if not cortina.exists():
        return
    tmp = audio.with_name("con_cortina.mp3")
    filtro = (
        "[1:a]atrim=0:6,afade=t=out:st=4:d=2,aresample=44100,aformat=channel_layouts=mono[intro];"
        "[1:a]atrim=0:5,afade=t=in:d=1,afade=t=out:st=3:d=2,aresample=44100,"
        "aformat=channel_layouts=mono[outro];"
        "[0:a]aresample=44100,aformat=channel_layouts=mono[voz];"
        "[intro][voz][outro]concat=n=3:v=0:a=1[out]"
    )
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio), "-i", str(cortina),
                    "-filter_complex", filtro, "-map", "[out]", "-b:a", "96k", str(tmp)],
                   check=True)
    tmp.replace(audio)


def duracion(ruta: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(ruta)], capture_output=True, text=True,
                       check=True)
    return float(r.stdout.strip())
