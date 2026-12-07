"""Videos para X (Twitter): uno por cada tema más buscado/comentado del día, con su tuit.

Toma las tendencias del día de Google Trends (Uruguay y Argentina) con sus noticias,
Gemini elige las más virales, escribe el tuit y un guion de 15-25 segundos por tema,
y manda cada video + su tuit por Telegram.
"""
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from . import config, video, voz
from .main import DIAS, MESES

CANTIDAD = 3  # videos por día
PAISES = ["UY", "AR"]
NS = {"ht": "https://trends.google.com/trending/rss"}

PROMPT = """
Sos el community manager de "Doble Shot" en X (Twitter), usuario @DobleShotPod: noticias
rápidas para Uruguay y Argentina. Abajo tenés los temas más buscados hoy, con sus noticias.

Elegí los {n} temas con más potencial de conversación en X (preferí tecnología, IA,
internet, famosos, deportes muy comentados, política fuerte, cosas insólitas). Evitá
muertes, tragedias, crímenes y temas de menores. Solo hechos que estén en las noticias.

Para cada tema devolvé:
- "tema": el tema tal cual aparece en la lista.
- "tuit": máximo 250 caracteres, en español rioplatense: arranca con el dato más fuerte,
  1 o 2 emojis, termina con una pregunta o una opinión que invite a responder, y 1 o 2
  hashtags (uno con el tema en tendencia). Sin links.
- "lineas": diálogo entre Morgan (hombre) y Ale (mujer) de 40 a 60 palabras (15-25 s).
  La primera frase es un gancho (sin saludar). Cierra con "Seguinos en DobleShotPod".
- "titulares": 2 frases MUY cortas (máximo 6 palabras) para la pantalla.

Respondé SOLO con JSON: {{"videos": [{{"tema": "...", "tuit": "...",
"lineas": [{{"habla": "Ale", "texto": "..."}}], "titulares": ["...", "..."]}}]}}
"""


def _texto(nodo, ruta):
    el = nodo.find(ruta, NS)
    return (el.text or "").strip() if el is not None and el.text else ""


def tendencias() -> list[dict]:
    temas, vistos = [], set()
    for pais in PAISES:
        try:
            r = requests.get(f"https://trends.google.com/trending/rss?geo={pais}",
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            raiz = ET.fromstring(r.content)
        except Exception as e:
            print(f"  ! tendencias {pais}: {e}")
            continue
        for item in raiz.iter("item"):
            tema = _texto(item, "title")
            if not tema or tema.lower() in vistos:
                continue
            vistos.add(tema.lower())
            noticias = [f"{_texto(n, 'ht:news_item_title')} ({_texto(n, 'ht:news_item_source')})"
                        for n in item.findall("ht:news_item", NS)]
            temas.append({"tema": tema, "pais": pais,
                          "busquedas": _texto(item, "ht:approx_traffic"),
                          "noticias": [n for n in noticias if n.strip(" ()")][:3]})
    print(f"  {len(temas)} temas en tendencia")
    return [t for t in temas if t["noticias"]]


def main():
    from google import genai
    from google.genai import types
    from . import telegram

    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    fecha_txt = f"{DIAS[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]}"
    config.SALIDA.mkdir(parents=True, exist_ok=True)

    temas = tendencias()
    if not temas:
        raise RuntimeError("No llegaron tendencias de Google Trends")
    lista = "\n".join(f"- {t['tema']} [{t['pais']}, {t['busquedas']} búsquedas]: "
                      + " | ".join(t["noticias"]) for t in temas[:40])

    cliente = genai.Client(api_key=config.GEMINI_API_KEY)
    for intento in range(3):
        try:
            resp = cliente.models.generate_content(
                model=config.MODELO_TEXTO, contents=PROMPT.format(n=CANTIDAD) + "\n" + lista,
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0.9))
            videos = json.loads(resp.text)["videos"][:CANTIDAD]
            if videos:
                break
        except Exception as e:
            print(f"  ! intento {intento + 1}: {e}")
            time.sleep(15)
    else:
        raise RuntimeError("Gemini no pudo elegir los temas")

    for i, v in enumerate(videos, 1):
        lineas = [{"habla": l.get("habla") if l.get("habla") in config.CONDUCTORES else "Ale",
                   "texto": l["texto"].replace("*", "").strip()}
                  for l in v.get("lineas", []) if l.get("texto", "").strip()]
        if not lineas:
            continue
        audio = config.SALIDA / f"x{i}.mp3"
        mp4 = config.SALIDA / f"x{i}.mp4"
        try:
            motor = voz.sintetizar(lineas, audio, permitir_respaldo=False)
        except Exception as e:
            print(f"  ! Video X {i} salteado: {e}")
            telegram.mensaje(f"⏭️ Salteé el video de X sobre «{v['tema']}»: no había voz "
                             f"natural disponible. Tuit igual, por si lo querés usar:")
            telegram.mensaje(v["tuit"])
            continue
        video.armar(v.get("titulares") or [v["tema"]], audio, config.DOCS / "portada.jpg", mp4,
                    voz.duracion(audio), fecha_txt, pie="Seguinos en X",
                    usuario=config.USUARIO_X)
        telegram.video(mp4, f"🐦 X · {i}/{len(videos)} · {v['tema']}")
        telegram.mensaje(re.sub(r"\s+\n", "\n", v["tuit"]).strip())
        print(f"  Video X {i}: {v['tema']} ({motor})")


if __name__ == "__main__":
    main()
