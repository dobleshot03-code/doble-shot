"""Junta las noticias candidatas de los feeds RSS."""
import calendar
import html
import re
import time

import feedparser
import requests

from . import config

UA = {"User-Agent": "Mozilla/5.0 (DobleShot podcast bot)"}


def _limpiar(texto: str, largo: int = 280) -> str:
    texto = re.sub(r"<[^>]+>", " ", texto or "")
    texto = html.unescape(re.sub(r"\s+", " ", texto)).strip()
    return texto[:largo]


def _leer_feed(nombre: str, url: str) -> list[dict]:
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        feed = feedparser.parse(r.content)
    except Exception as e:  # una fuente caída no frena el episodio
        print(f"  ! {nombre}: {e}")
        return []
    limite = time.time() - config.HORAS_ATRAS * 3600
    salida = []
    for e in feed.entries:
        fecha = e.get("published_parsed") or e.get("updated_parsed")
        ts = calendar.timegm(fecha) if fecha else None
        if ts and ts < limite:
            continue
        titulo = _limpiar(e.get("title", ""), 200)
        if not titulo:
            continue
        salida.append({
            "fuente": nombre,
            "titulo": titulo,
            "resumen": _limpiar(e.get("summary", "")),
            "link": e.get("link", ""),
            "ts": ts or 0,
        })
    print(f"  {nombre}: {len(salida)} noticias")
    return salida


def _clave(titulo: str) -> str:
    return re.sub(r"[^a-z0-9]", "", titulo.lower())[:60]


def juntar() -> dict[str, list[dict]]:
    """Devuelve {categoria: [noticias]} con un id único por noticia."""
    resultado = {}
    contador = 0
    for categoria, fuentes in config.FUENTES.items():
        print(f"Leyendo {categoria}...")
        vistas, items = set(), []
        for nombre, url in fuentes:
            for n in _leer_feed(nombre, url):
                k = _clave(n["titulo"])
                if k in vistas:
                    continue
                vistas.add(k)
                items.append(n)
        items.sort(key=lambda n: n["ts"], reverse=True)
        items = items[: config.MAX_POR_CATEGORIA]
        for n in items:
            contador += 1
            n["id"] = f"{categoria[0].upper()}{contador}"
        resultado[categoria] = items
    return resultado
