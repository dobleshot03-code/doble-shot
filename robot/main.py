"""Genera el episodio del día de Doble Shot.

Uso:
    python -m robot.main               # episodio real (necesita GEMINI_API_KEY)
    python -m robot.main --simulacion  # prueba sin internet ni claves
"""
import json
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config, feed, video, voz

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
HISTORIAL = config.DATOS / "historial.json"


def _asegurar_portada():
    """Si subiste la portada como PNG (o con otro nombre), la deja lista como portada.jpg."""
    destino = config.DOCS / "portada.jpg"
    if destino.exists():
        return
    from PIL import Image
    candidatas = [p for p in config.DOCS.iterdir()
                  if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and p != destino]
    if not candidatas:
        raise RuntimeError("Falta la portada: subí una imagen cuadrada a la carpeta docs/")
    img = Image.open(candidatas[0]).convert("RGB")
    lado = min(max(img.width, 2048), 3000)  # Spotify pide entre 1400 y 3000 px
    img.resize((lado, lado), Image.LANCZOS).save(destino, quality=80, optimize=True,
                                                 progressive=True)
    print(f"Portada creada desde {candidatas[0].name}")


def _cargar_historial() -> list:
    return json.loads(HISTORIAL.read_text(encoding="utf-8")) if HISTORIAL.exists() else []


def _simulacion_datos():
    noticias = {"tecnologia": [{"id": "T1", "fuente": "Prueba", "titulo": "Noticia tech de prueba",
                                "resumen": "", "link": "https://example.com/1", "ts": 0}],
                "internacional": [], "chisme": []}
    clima = {"Montevideo": {"maxima": 27, "minima": 16, "lluvia_pct": 0, "cielo": "despejado"}}
    g = {
        "titulo": "Episodio de prueba",
        "resumen": "Este es un episodio de prueba del robot de Doble Shot.",
        "noticias_usadas": ["T1"],
        "lineas": [
            {"habla": "Morgan", "texto": "Buen día. Café servido, arrancamos con Doble Shot."},
            {"habla": "Ale", "texto": "Esto es una prueba del robot."},
            {"habla": "Morgan", "texto": "Esto fue Doble Shot."},
            {"habla": "Ale", "texto": "Y ya estás al día. Buen día."},
        ],
        "tiktok_lineas": [{"habla": "Ale", "texto": "Adelanto de prueba."}],
        "tiktok_titulares": ["Nvidia en el Senado", "Alerta por el cifrado",
                             "DeepSeek cambia de rumbo", "Chisme del día"],
        "tiktok_caption": "Tu resumen de la mañana en 5 minutos ☕ #noticias #tecnologia #uruguay",
    }
    return noticias, clima, g


def _audio_simulado(lineas, destino):
    """Tonos en lugar de voces, para probar el circuito sin internet."""
    import subprocess
    segundos = max(3, sum(len(l["texto"].split()) for l in lineas) * 0.4)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"sine=frequency=440:duration={segundos}", "-b:a", "96k", str(destino)],
                   check=True)
    return "simulacion"


def main(simulacion: bool = False):
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    fecha_txt = f"{DIAS[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]}"
    fecha_corta = ahora.strftime("%Y-%m-%d")
    config.SALIDA.mkdir(parents=True, exist_ok=True)
    _asegurar_portada()
    historial = _cargar_historial()

    if simulacion:
        noticias, clima, g = _simulacion_datos()
    else:
        from . import clima as modulo_clima, fuentes, guion
        if not config.GEMINI_API_KEY:
            sys.exit("Falta GEMINI_API_KEY")
        print("1/5 Juntando noticias...")
        noticias = fuentes.juntar()
        if sum(len(v) for v in noticias.values()) < 10:
            raise RuntimeError("Llegaron muy pocas noticias de los feeds; reviso mañana.")
        print("2/5 Clima...")
        clima = modulo_clima.pronostico()
        print("3/5 Escribiendo el guion con Gemini...")
        g = guion.escribir(noticias, clima, historial, fecha_txt)

    print("4/5 Generando voces...")
    audio = config.SALIDA / f"doble-shot-{fecha_corta}-{ahora:%H%M}.mp3"
    teaser = config.SALIDA / "tiktok.mp3"
    if simulacion:
        motor = _audio_simulado(g["lineas"], audio)
        _audio_simulado(g["tiktok_lineas"], teaser)
    else:
        motor = voz.sintetizar(g["lineas"], audio)
        try:
            voz.sintetizar(g["tiktok_lineas"], teaser, permitir_respaldo=False)
        except Exception as e:
            print(f"  ! Video de la mañana salteado: {e}")
            teaser = None
    dur = voz.duracion(audio)

    print("5/5 Video para TikTok y feed...")
    portada = config.DOCS / "portada.jpg"
    if teaser:
        video.armar(g["tiktok_titulares"], teaser, portada, config.SALIDA / "tiktok.mp4",
                    voz.duracion(teaser), fecha_txt)

    # Fuentes reales del episodio (salen de las noticias candidatas, no de Gemini)
    por_id = {n["id"]: n for items in noticias.values() for n in items}
    usadas = [por_id[i] for i in g.get("noticias_usadas", []) if i in por_id]

    tag = f"ep-{fecha_corta}"
    episodio = {
        "fecha_iso": ahora.isoformat(),
        "titulo": f"{ahora.day} {MESES[ahora.month - 1][:3]} · {g['titulo']}",
        "resumen": g.get("resumen", ""),
        "descripcion_html": feed.descripcion_html(g.get("resumen", ""), usadas),
        "url_audio": config.url_audio(tag, audio.name),
        "bytes": audio.stat().st_size,
        "duracion": dur,
        "guid": f"doble-shot-{fecha_corta}-{ahora:%H%M}",
    }
    # si se regenera el mismo día, reemplaza el episodio anterior de ese día
    episodios = [e for e in feed.cargar()
                 if not e["guid"].startswith(f"doble-shot-{fecha_corta}")] + [episodio]
    feed.guardar(episodios)
    feed.generar(episodios)

    historial = [h for h in historial if h.get("fecha") != fecha_corta]
    historial.append({"fecha": fecha_corta,
                      "temas": [n["titulo"] for n in usadas],
                      "apertura": g["lineas"][0]["texto"] if g["lineas"] else ""})
    HISTORIAL.write_text(json.dumps(historial[-30:], ensure_ascii=False, indent=2),
                         encoding="utf-8")

    meta = {"tag": tag, "archivo": audio.name, "titulo": episodio["titulo"],
            "duracion": dur, "motor_voz": motor, "tiktok_caption": g["tiktok_caption"],
            "palabras": sum(len(l["texto"].split()) for l in g["lineas"])}
    (config.SALIDA / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    (config.SALIDA / "guion.txt").write_text(
        "\n\n".join(f"{l['habla']}: {l['texto']}" for l in g["lineas"]), encoding="utf-8")
    print(f"Listo: {episodio['titulo']} ({dur:.0f} s, voz {motor})")


if __name__ == "__main__":
    main(simulacion="--simulacion" in sys.argv)
