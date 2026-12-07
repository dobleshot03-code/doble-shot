"""Le pide a Gemini que elija las noticias y escriba el guion del día."""
import json
import random
import time

from . import config

ESTILO = """
Sos el equipo de guionistas de "Doble Shot: Ponete al día", un noticiero diario en
formato podcast, con estilo de resumen informativo tipo CNN: claro, ágil, con algo de
humor liviano pero sin exagerar. Dura unos 5 minutos.

CONDUCTORES
- Morgan (hombre) y Ale (mujer). Se turnan, se dan pie, hacen algún comentario breve.
- Hablan en español rioplatense suave (voseo natural: "fijate", "mirá"), sin modismos
  forzados ni exagerados.

ESTRUCTURA OBLIGATORIA, EN ESTE ORDEN
1. Apertura: "Buen día" + una referencia al café (nunca al mate). NUNCA decir la hora.
   Variá la frase de apertura cada día (no repitas las de los episodios anteriores).
2. Clima: UNA sola frase corta con Montevideo y Buenos Aires juntas: cielo_durante_el_dia y
   máxima. Respetá la "instruccion" de cada ciudad sobre la lluvia.
3. Tecnología: 6 o 7 noticias (es el bloque principal). IA, empresas tech, ciberseguridad,
   gadgets, videojuegos, redes sociales, espacio, ciencia aplicada.
4. Internacionales: exactamente 3 noticias del mundo que NO sean de política (nada de gobiernos,
   elecciones, partidos, diplomacia ni guerras). Elegí las más importantes o llamativas de
   ciencia, economía y negocios, salud, clima y medio ambiente, espacio, cultura, deportes o
   curiosidades.
5. Uruguay: exactamente 1 noticia, la más destacada del día EN Uruguay (que pase en Uruguay o
   tenga protagonistas uruguayos; nunca una noticia internacional contada por un medio uruguayo).
6. Argentina: exactamente 1 noticia, la más destacada del día EN Argentina (que pase en
   Argentina o tenga protagonistas argentinos).
7. Chisme: 1 noticia de farándula/espectáculos para cerrar, en tono liviano.
8. Cierre: Morgan dice "Esto fue Doble Shot" y Ale cierra con "Y ya estás al día" o una
   variante, más "Buen día".

REGLAS
- Largo total de lo hablado: entre {min} y {max} palabras.
- Evitá noticias sobre muertes, ataques con víctimas o tragedias, salvo que sea algo que
  realmente cambie el mundo. Preferí ciencia, economía, tecnología, salud y clima.
- Contá cada noticia con tus propias palabras. No copies frases de las fuentes. Podés
  nombrar el medio ("según Reuters...") cuando aporte.
- Solo usá hechos que estén en las noticias candidatas. No inventes datos, cifras ni nombres.
- El chisme siempre como "se reporta que", "según TMZ", nunca como hecho confirmado si
  la fuente no lo confirma. Nada de contenido sexual explícito ni de menores.
- No digas "las fuentes están en la descripción" ni menciones links.
- No repitas noticias que ya se contaron en los episodios anteriores (lista abajo),
  salvo que haya una novedad importante; en ese caso contá solo la novedad.
- Escribí todo en texto plano para ser leído en voz alta: sin emojis, sin asteriscos,
  sin siglas raras sin explicar, números escritos de forma que se lean bien.
- Podés usar la etiqueta <laugh> (risa) como mucho 2 veces en todo el episodio, solo
  donde quede natural (por ejemplo en el chisme). No uses otras etiquetas.

ADEMÁS, un video corto para TikTok/Reels (pensado para que se comparta):
- "tiktok_lineas": diálogo de 70 a 100 palabras (30-40 segundos). La PRIMERA frase es un
  gancho fuerte que en 2 segundos haga quedarse (una pregunta o dato sorprendente, sin
  "hola" ni "buen día"). Contá 3 noticias muy rápido, la más impactante primero. Cerrá con
  una pregunta al público para que comente (ej: "¿Vos qué opinás?").
- "tiktok_titulares": 3 o 4 titulares MUY cortos (máximo 6 palabras), en el orden del video.
- "tiktok_caption": máximo 220 caracteres: una frase gancho + la pregunta para comentar +
  5 o 6 hashtags (mezclá generales como #noticias #parati con temáticos como #ia
  #tecnologia #uruguay #argentina). Nada más.

RESPONDÉ SOLO con un JSON válido con esta forma:
{{
  "titulo": "título del episodio, corto y atractivo (máx 70 caracteres)",
  "resumen": "2 o 3 frases que resuman el episodio",
  "noticias_usadas": ["ids de las noticias usadas, en orden"],
  "lineas": [{{"habla": "Morgan", "texto": "..."}}, {{"habla": "Ale", "texto": "..."}}],
  "tiktok_lineas": [{{"habla": "Ale", "texto": "..."}}],
  "tiktok_titulares": ["...", "...", "...", "..."],
  "tiktok_caption": "..."
}}
""".format(min=config.PALABRAS_MIN, max=config.PALABRAS_MAX)


def _armar_prompt(noticias: dict, clima: dict, historial: list, fecha_txt: str) -> str:
    bloques = [ESTILO, f"\nFECHA DEL EPISODIO: {fecha_txt}\n"]
    bloques.append("CLIMA DE HOY: " + json.dumps(clima, ensure_ascii=False))
    previos = [t for ep in historial[-7:] for t in ep.get("temas", [])]
    bloques.append("\nNOTICIAS YA CONTADAS EN EPISODIOS ANTERIORES:\n- " +
                   ("\n- ".join(previos) if previos else "(ninguna)"))
    aperturas = [ep.get("apertura", "") for ep in historial[-7:] if ep.get("apertura")]
    if aperturas:
        bloques.append("\nAPERTURAS USADAS ANTES (no las repitas):\n- " + "\n- ".join(aperturas))
    for categoria, items in noticias.items():
        bloques.append(f"\nNOTICIAS CANDIDATAS – {categoria.upper()}:")
        for n in items:
            bloques.append(f"[{n['id']}] ({n['fuente']}) {n['titulo']} — {n['resumen']}")
    return "\n".join(bloques)


def contar_palabras(lineas: list) -> int:
    return sum(len(l["texto"].split()) for l in lineas)


def _validar(g: dict) -> dict:
    for campo in ("titulo", "lineas", "tiktok_lineas", "tiktok_titulares", "tiktok_caption"):
        if not g.get(campo):
            raise ValueError(f"Falta el campo {campo}")
    for lista in ("lineas", "tiktok_lineas"):
        g[lista] = [
            {"habla": l["habla"] if l.get("habla") in config.CONDUCTORES else "Morgan",
             "texto": l["texto"].replace("*", "").strip()}
            for l in g[lista] if l.get("texto", "").strip()
        ]
    return g


def escribir(noticias: dict, clima: dict, historial: list, fecha_txt: str) -> dict:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.GEMINI_API_KEY)
    prompt = _armar_prompt(noticias, clima, historial, fecha_txt)
    ultimo_error = None
    for intento in range(4):
        try:
            extra = ""
            if intento and ultimo_error:
                extra = f"\n\nCORRECCIÓN DEL INTENTO ANTERIOR: {ultimo_error}"
            resp = cliente.models.generate_content(
                model=config.MODELO_TEXTO,
                contents=prompt + extra,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.9,
                ),
            )
            g = _validar(json.loads(resp.text))
            palabras = contar_palabras(g["lineas"])
            print(f"  Guion: {palabras} palabras")
            if palabras > config.PALABRAS_MAX + 120:
                ultimo_error = (f"El guion tenía {palabras} palabras; tiene que tener como "
                                f"máximo {config.PALABRAS_MAX}. Acortalo.")
                continue
            if palabras < config.PALABRAS_MIN - 80 and intento < 3:
                ultimo_error = (f"El guion tenía solo {palabras} palabras; tiene que tener entre "
                                f"{config.PALABRAS_MIN} y {config.PALABRAS_MAX}. Desarrollá un "
                                f"poco más cada noticia (contexto y por qué importa).")
                continue
            return g
        except Exception as e:
            ultimo_error = f"Respuesta inválida ({e}). Respondé solo con el JSON pedido."
            print(f"  ! intento {intento + 1}: {e}")
            time.sleep(10 + random.random() * 10)
    raise RuntimeError(f"Gemini no pudo escribir el guion: {ultimo_error}")
