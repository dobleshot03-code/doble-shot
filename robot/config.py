"""Configuración general de Doble Shot.

Todo lo que se puede querer cambiar sin tocar el resto del código está acá.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"            # lo que publica GitHub Pages (feed + portada)
DATOS = RAIZ / "data"           # historial y lista de episodios
SALIDA = RAIZ / "salida"        # archivos del día (no se suben al repo)

# --- Podcast -------------------------------------------------------------
PODCAST_TITULO = "Doble Shot: Ponete al día"
PODCAST_AUTOR = "Doble Shot"
PODCAST_DESCRIPCION = (
    "Tu resumen de noticias de cada mañana en 5 minutos: tecnología, lo más "
    "importante del mundo y un chisme para cerrar. Con Morgan y Ale. "
    "Un episodio nuevo todos los días antes de las 6:00 (hora de Uruguay). "
    "Las voces de Morgan y Ale son generadas con inteligencia artificial."
)
PODCAST_EMAIL = os.environ.get("PODCAST_EMAIL", "")
PODCAST_IDIOMA = "es"
ZONA_HORARIA = "America/Montevideo"

# --- Conductores y voces -------------------------------------------------
CONDUCTORES = ["Morgan", "Ale"]
# Voces de Gemini (se pueden cambiar por otras de la lista de Google AI Studio)
VOZ_GEMINI = {
    "Morgan": os.environ.get("GEMINI_VOZ_MORGAN") or "Rami",
    "Ale": os.environ.get("GEMINI_VOZ_ALE") or "Cleo",
}
# Voces de respaldo (gratis, acento uruguayo) si Gemini no responde
VOZ_RESPALDO = {"Morgan": "es-UY-MateoNeural", "Ale": "es-UY-ValentinaNeural"}

# --- Modelos de Gemini (se pueden cambiar desde las variables del repo) ---
MODELO_TEXTO = os.environ.get("GEMINI_TEXT_MODEL") or "gemini-3.5-flash-lite"
MODELO_VOZ = os.environ.get("GEMINI_TTS_MODEL") or "gemini-3.8-flash-tts"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

USUARIO_TIKTOK = "@dobleshotpodcast"
USUARIO_INSTAGRAM = "@dobleshot_podcast"
USUARIO_X = "@DobleShotPod"

# --- Telegram -------------------------------------------------------------
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

# --- Duración --------------------------------------------------------------
PALABRAS_MIN = 750
PALABRAS_MAX = 950   # ~5-6 minutos hablado

# --- Clima ----------------------------------------------------------------
CIUDADES = {
    "Montevideo": (-34.9011, -56.1645),
    "Buenos Aires": (-34.6037, -58.3816),
}

# --- Fuentes de noticias (RSS) --------------------------------------------
GN = "https://news.google.com/rss/headlines/section/topic/{t}?hl=es-419&gl=UY&ceid=UY:es-419"
GN_PAIS = "https://news.google.com/rss/headlines/section/topic/NATION?hl=es-419&gl={p}&ceid={p}:es-419"
GN_PORTADA = "https://news.google.com/rss?hl=es-419&gl={p}&ceid={p}:es-419"
GN_BUSCAR = "https://news.google.com/rss/search?q={q}&hl=es-419&gl=UY&ceid=UY:es-419"
FUENTES = {
    "tecnologia": [
        ("Techmeme", "https://www.techmeme.com/feed.xml"),
        ("The Verge", "https://www.theverge.com/rss/index.xml"),
        ("TechCrunch", "https://techcrunch.com/feed/"),
        ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index"),
        ("Xataka", "https://www.xataka.com/feedburner.xml"),
        ("Google Noticias", GN.format(t="TECHNOLOGY")),
    ],
    "internacional": [
        ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("DW Español", "https://rss.dw.com/rdf/rss-sp-all"),
        ("France 24", "https://www.france24.com/es/rss"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
        ("Google Noticias", GN.format(t="WORLD")),
    ],
    "uruguay": [  # solo medios uruguayos, para que la noticia sea de Uruguay
        ("Montevideo Portal", GN_BUSCAR.format(q="site:montevideo.com.uy+when:1d")),
        ("El Observador", GN_BUSCAR.format(q="site:elobservador.com.uy+when:1d")),
        ("la diaria", GN_BUSCAR.format(q="site:ladiaria.com.uy+when:1d")),
        ("Subrayado", GN_BUSCAR.format(q="site:subrayado.com.uy+when:1d")),
        ("El País Uruguay", GN_BUSCAR.format(q="site:elpais.com.uy+when:1d")),
    ],
    "argentina": [  # solo medios argentinos
        ("Google Noticias Argentina", GN_PAIS.format(p="AR")),
        ("Infobae", GN_BUSCAR.format(q="site:infobae.com/politica+when:1d")),
        ("La Nación", GN_BUSCAR.format(q="site:lanacion.com.ar+when:1d")),
        ("Clarín", GN_BUSCAR.format(q="site:clarin.com+when:1d")),
    ],
    "chisme": [
        ("TMZ", "https://www.tmz.com/rss.xml"),
        ("E! News", "https://www.eonline.com/syndication/feeds/rssfeeds/topstories.xml"),
        ("Page Six", "https://pagesix.com/feed/"),
        ("Google Noticias", GN.format(t="ENTERTAINMENT")),
    ],
}
HORAS_ATRAS = 30            # solo noticias de las últimas ~30 horas
MAX_POR_CATEGORIA = 45      # candidatas que se le pasan a Gemini

# --- Repositorio / publicación --------------------------------------------
REPO = os.environ.get("GITHUB_REPOSITORY", "usuario/doble-shot")


def url_pages() -> str:
    dueno, nombre = REPO.split("/", 1)
    return f"https://{dueno.lower()}.github.io/{nombre}/"


def url_audio(tag: str, archivo: str) -> str:
    return f"https://github.com/{REPO}/releases/download/{tag}/{archivo}"
