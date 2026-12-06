"""Convierte el guion en audio con dos voces.

Primero intenta con Gemini (voces de Google). Si falla, usa voces de respaldo
gratuitas con acento uruguayo (edge-tts), así el episodio sale igual.
"""
import asyncio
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


def _wav(pcm: bytes, ruta: Path):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FREQ)
        w.writeframes(pcm)


def _gemini(lineas: list, carpeta: Path) -> list[Path]:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.GEMINI_API_KEY)
    voces = [
        types.SpeakerVoiceConfig(
            speaker=nombre,
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz)),
        )
        for nombre, voz in config.VOZ_GEMINI.items()
    ]
    partes = []
    for i, bloque in enumerate(_bloques(lineas)):
        texto = "\n".join(f"{l['habla']}: {l['texto']}" for l in bloque)
        indicacion = (
            "Leé este diálogo de un noticiero matutino en español rioplatense, con tono "
            "de conductores de noticias: claro, ágil y cálido, ritmo natural.\n\n" + texto
        )
        for intento in range(4):
            try:
                resp = cliente.models.generate_content(
                    model=config.MODELO_VOZ,
                    contents=indicacion,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                                speaker_voice_configs=voces)),
                    ),
                )
                pcm = resp.candidates[0].content.parts[0].inline_data.data
                ruta = carpeta / f"g{i:02d}.wav"
                _wav(pcm, ruta)
                partes.append(ruta)
                print(f"  Voz Gemini tramo {i + 1}: ok")
                break
            except Exception as e:
                print(f"  ! Voz Gemini tramo {i + 1}, intento {intento + 1}: {e}")
                if intento == 3 or "INVALID_ARGUMENT" in str(e) or "NOT_FOUND" in str(e):
                    raise
                time.sleep(20 * (intento + 1))
    return partes


def _respaldo(lineas: list, carpeta: Path) -> list[Path]:
    import edge_tts

    async def generar():
        rutas = []
        for i, l in enumerate(lineas):
            ruta = carpeta / f"e{i:03d}.mp3"
            await edge_tts.Communicate(
                l["texto"], config.VOZ_RESPALDO[l["habla"]], rate="+5%"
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
"""Convierte el guion en audio con dos voces.

Primero intenta con Gemini (voces de Google). Si falla, usa voces de respaldo
gratuitas con acento uruguayo (edge-tts), así el episodio sale igual.
"""
import asyncio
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


def _wav(pcm: bytes, ruta: Path):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FREQ)
        w.writeframes(pcm)


def _gemini(lineas: list, carpeta: Path) -> list[Path]:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.GEMINI_API_KEY)
    voces = [
        types.SpeakerVoiceConfig(
            speaker=nombre,
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz)),
        )
        for nombre, voz in config.VOZ_GEMINI.items()
    ]
    partes = []
    for i, bloque in enumerate(_bloques(lineas)):
        texto = "\n".join(f"{l['habla']}: {l['texto']}" for l in bloque)
        indicacion = (
            "Leé este diálogo de un noticiero matutino en español rioplatense, con tono "
            "de conductores de noticias: claro, ágil y cálido, ritmo natural.\n\n" + texto
        )
        for intento in range(4):
            try:
                resp = cliente.models.generate_content(
                    model=config.MODELO_VOZ,
                    contents=indicacion,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                                speaker_voice_configs=voces)),
                    ),
                )
                pcm = resp.candidates[0].content.parts[0].inline_data.data
                ruta = carpeta / f"g{i:02d}.wav"
                _wav(pcm, ruta)
                partes.append(ruta)
                print(f"  Voz Gemini tramo {i + 1}: ok")
                break
            except Exception as e:
                print(f"  ! Voz Gemini tramo {i + 1}, intento {intento + 1}: {e}")
                if intento == 3:
                    raise
                time.sleep(20 * (intento + 1))
    return partes


def _respaldo(lineas: list, carpeta: Path) -> list[Path]:
    import edge_tts

    async def generar():
        rutas = []
        for i, l in enumerate(lineas):
            ruta = carpeta / f"e{i:03d}.mp3"
            await edge_tts.Communicate(
                l["texto"], config.VOZ_RESPALDO[l["habla"]], rate="+5%"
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
            for p in partes:
                f.write(f"file '{p.resolve()}'\nfile '{silencio}'\n")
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
