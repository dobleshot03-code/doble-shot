"""Genera el feed RSS del podcast (lo leen Spotify, YouTube Music y cualquier app)."""
import json
from datetime import datetime, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

from . import config

ARCHIVO_EPISODIOS = config.DATOS / "episodios.json"
MAX_EN_FEED = 120


def cargar() -> list:
    if ARCHIVO_EPISODIOS.exists():
        return json.loads(ARCHIVO_EPISODIOS.read_text(encoding="utf-8"))
    return []


def guardar(episodios: list):
    config.DATOS.mkdir(parents=True, exist_ok=True)
    ARCHIVO_EPISODIOS.write_text(json.dumps(episodios, ensure_ascii=False, indent=2),
                                 encoding="utf-8")


def _hms(segundos: float) -> str:
    s = int(round(segundos))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def generar(episodios: list):
    base = config.url_pages()
    portada = base + "portada.jpg"
    email = escape(config.PODCAST_EMAIL)
    items = []
    for ep in sorted(episodios, key=lambda e: e["fecha_iso"], reverse=True)[:MAX_EN_FEED]:
        fecha = datetime.fromisoformat(ep["fecha_iso"])
        items.append(f"""    <item>
      <title>{escape(ep['titulo'])}</title>
      <description><![CDATA[{ep['descripcion_html']}]]></description>
      <itunes:summary>{escape(ep['resumen'])}</itunes:summary>
      <enclosure url="{escape(ep['url_audio'])}" length="{ep['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">{escape(ep['guid'])}</guid>
      <pubDate>{format_datetime(fecha)}</pubDate>
      <itunes:duration>{_hms(ep['duracion'])}</itunes:duration>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
      <itunes:image href="{portada}"/>
    </item>""")
    ahora = format_datetime(datetime.now(timezone.utc))
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
     xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">
  <channel>
    <title>{escape(config.PODCAST_TITULO)}</title>
    <link>{base}</link>
    <atom:link href="{base}feed.xml" rel="self" type="application/rss+xml"/>
    <language>{config.PODCAST_IDIOMA}</language>
    <description>{escape(config.PODCAST_DESCRIPCION)}</description>
    <itunes:summary>{escape(config.PODCAST_DESCRIPCION)}</itunes:summary>
    <itunes:author>{escape(config.PODCAST_AUTOR)}</itunes:author>
    <itunes:owner>
      <itunes:name>{escape(config.PODCAST_AUTOR)}</itunes:name>
      <itunes:email>{email}</itunes:email>
    </itunes:owner>
    <itunes:image href="{portada}"/>
    <image><url>{portada}</url><title>{escape(config.PODCAST_TITULO)}</title><link>{base}</link></image>
    <itunes:category text="News"><itunes:category text="Daily News"/></itunes:category>
    <itunes:category text="Technology"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:type>episodic</itunes:type>
    <lastBuildDate>{ahora}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""
    config.DOCS.mkdir(parents=True, exist_ok=True)
    (config.DOCS / "feed.xml").write_text(xml, encoding="utf-8")


def descripcion_html(resumen: str, fuentes: list[dict]) -> str:
    partes = [f"<p>{escape(resumen)}</p>"]
    if fuentes:
        partes.append("<p>Fuentes:</p><ul>")
        for f in fuentes:
            partes.append(f'<li><a href="{escape(f["link"])}">{escape(f["fuente"])}: '
                          f'{escape(f["titulo"])}</a></li>')
        partes.append("</ul>")
    partes.append("<p>Las voces de Morgan y Ale son generadas con inteligencia artificial.</p>")
    return "".join(partes)
