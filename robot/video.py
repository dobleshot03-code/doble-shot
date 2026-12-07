"""Arma el video vertical (1080x1920) para TikTok con el adelanto del día."""
import subprocess
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config

ANCHO, ALTO = 1080, 1920
FUENTES_TTF = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]


def _fuente(tamano: int):
    for f in FUENTES_TTF:
        if Path(f).exists():
            return ImageFont.truetype(f, tamano)
    return ImageFont.load_default()


# Colores de la portada
CREMA = (246, 236, 220)
VIOLETA = (91, 44, 111)
NARANJA = (232, 85, 43)
NEGRO = (26, 22, 20)


def _fondo(portada: Image.Image) -> Image.Image:
    fondo = Image.new("RGB", (ANCHO, ALTO), CREMA)
    d = ImageDraw.Draw(fondo)
    d.ellipse((-420, -380, 520, 460), fill=VIOLETA)        # mancha violeta arriba
    d.ellipse((620, 1560, 1500, 2360), fill=NARANJA)       # mancha naranja abajo
    fondo = fondo.filter(ImageFilter.GaussianBlur(2))
    tapa = portada.convert("RGB").resize((600, 600))
    fondo.paste(tapa, ((ANCHO - 600) // 2, 150))
    return fondo


def _cuadro(fondo, titular: str, numero: int, total: int, fecha_txt: str,
            pie: str = "Episodio completo en Spotify", usuario: str = "") -> Image.Image:
    img = fondo.copy()
    d = ImageDraw.Draw(img)
    chica, media, grande = _fuente(40), _fuente(46), _fuente(80)
    # fecha en cinta violeta, como "Ponete al día" en la portada
    d.rounded_rectangle((ANCHO // 2 - 330, 800, ANCHO // 2 + 330, 870), 18, fill=VIOLETA)
    d.text((ANCHO // 2, 835), fecha_txt.upper(), font=chica, fill=CREMA, anchor="mm")
    lineas = textwrap.wrap(titular.upper(), width=17)[:4]
    y = 1060 - (len(lineas) - 1) * 50
    for linea in lineas:
        d.text((ANCHO // 2, y), linea, font=grande, fill=NEGRO, anchor="mm")
        y += 100
    d.text((ANCHO // 2, 1390), f"{numero} / {total}", font=chica, fill=VIOLETA, anchor="mm")
    d.rounded_rectangle((ANCHO // 2 - 430, 1700, ANCHO // 2 + 430, 1790), 24, fill=NEGRO)
    d.text((ANCHO // 2, 1745), pie, font=media, fill=CREMA, anchor="mm")
    d.text((ANCHO // 2, 1840), usuario or config.USUARIO_TIKTOK, font=chica, fill=NEGRO, anchor="mm")
    return img


def armar(titulares: list[str], audio: Path, portada: Path, destino: Path,
          duracion_audio: float, fecha_txt: str, pie: str = "Episodio completo en Spotify",
          usuario: str = ""):
    titulares = [t for t in titulares if t.strip()][:5] or [config.PODCAST_TITULO]
    fondo = _fondo(Image.open(portada))
    por_cuadro = duracion_audio / len(titulares)
    with tempfile.TemporaryDirectory() as tmp:
        lista = Path(tmp) / "cuadros.txt"
        with open(lista, "w") as f:
            for i, t in enumerate(titulares):
                ruta = Path(tmp) / f"c{i}.png"
                _cuadro(fondo, t, i + 1, len(titulares), fecha_txt, pie, usuario).save(ruta)
                f.write(f"file '{ruta}'\nduration {por_cuadro:.2f}\n")
            f.write(f"file '{ruta}'\n")  # requisito del concat de ffmpeg
        filtro = (
            "[1:a]showwaves=s=900x160:mode=cline:rate=30:colors=0x5B2C6F[ondas];"
            "[0:v][ondas]overlay=(W-w)/2:1480,format=yuv420p[v]"
        )
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(lista),
            "-i", str(audio),
            "-filter_complex", filtro, "-map", "[v]", "-map", "1:a",
            "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
            str(destino),
        ], check=True)
