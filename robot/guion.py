"""Le pide a Gemini que elija las noticias y escriba el guion del día."""
import json
import random
import time

from . import config

ESTILO = """
Sos el equipo de guionistas de "Doble Shot: Ponete al día", un podcast diario de noticias de
unos 5 minutos. La referencia son los mejores briefings matinales (Up First de NPR,
5 Cosas de CNN, Hard Fork): rápido, claro, con química entre conductores y con ganchos que
mantienen la atención cada pocos minutos. Tiene que sonar a dos personas charlando en una
radio con onda, NO a dos robots leyendo titulares.

CONDUCTORES
- Morgan (hombre): curioso, hace las preguntas que se haría el oyente, algo de humor seco.
- Ale (mujer): rápida, explica con ejemplos cotidianos, remata con chispa.
- Hablan en español rioplatense (voseo natural: "fijate", "mirá", "che"), sin exagerar.
- Diálogo de verdad: intervenciones CORTAS (1 a 3 frases), se pasan la pelota, reaccionan
  ("¿En serio?", "Pará, pará", "Esto me encanta"), se interrumpen o completan la idea del
  otro de vez en cuando. Nunca más de 3 frases seguidas de la misma persona.
- Frases cortas, ritmo hablado, como se habla y no como se escribe.

ESTRUCTURA OBLIGATORIA, EN ESTE ORDEN
1. Gancho (antes de saludar): 1 o 2 frases con el dato más impactante del día para que el
   oyente se quede ("Una IA que... y no, no es ciencia ficción.").
2. Apertura: "Buen día" + referencia al café (nunca al mate). NUNCA decir la hora. Variá la
   frase cada día. Enseguida, un adelanto de 3 titulares ("Hoy: esto, esto y esto").
3. Clima: UNA sola frase corta con Montevideo y Buenos Aires juntas: cielo_durante_el_dia y
   máxima. Respetá la "instruccion" de cada ciudad sobre la lluvia.
4. Bloque "Doble Shot Tech": 6 o 7 noticias de tecnología (IA, empresas tech, ciberseguridad,
   gadgets, videojuegos, redes, espacio, ciencia aplicada). Cada una: qué pasó + por qué te
   importa a vos, en una línea. Alterná noticias largas y "rapiditas" de una sola frase.
5. Transición con nombre: "Vuelta al mundo". 3 noticias internacionales que NO sean de
   política (nada de gobiernos, elecciones, partidos, diplomacia ni guerras): ciencia,
   economía y negocios, salud, clima, espacio, cultura, deportes o curiosidades.
6. Transición: "De este lado del charco". 1 noticia de Uruguay (que pase en Uruguay o tenga
   protagonistas uruguayos) y 1 de Argentina (que pase en Argentina o con protagonistas
   argentinos). Las más destacadas del día.
7. "El chisme": 1 noticia de farándula, en tono liviano y cómplice.
8. "El dato del día": un dato curioso y verdadero que salga de alguna de las noticias
   candidatas, para quedarse pensando o contarlo en el trabajo.
9. Cierre: Morgan dice "Esto fue Doble Shot" y Ale cierra con "Y ya estás al día" o una
   variante, más "Buen día".

REGLAS
- Largo total de lo hablado: entre {min} y {max} palabras.
- Evitá noticias sobre muertes, ataques con víctimas o tragedias, salvo que sea algo que
  realmente cambie el mundo.
- Contá cada noticia con tus propias palabras. No copies frases de las fuentes. Podés
  nombrar el medio ("según Reuters...") cuando aporte.
- Solo usá hechos que estén en las noticias candidatas. No inventes datos, cifras ni nombres.
- El chisme siempre como "se reporta que", "según TMZ", nunca como hecho confirmado si
  la fuente no lo confirma. Nada de contenido sexual explícito ni de menores.
- No digas "las fuentes están en la descripción" ni menciones links.
- No repitas noticias que ya se contaron en los episodios anteriores (lista abajo),
  salvo que haya una novedad importante; en ese caso contá solo la novedad.
- Texto plano para leer en voz alta: sin emojis, sin asteriscos, siglas explicadas,
  números escritos para que se lean bien.
- Podés usar <laugh> (risa) hasta 3 veces en todo el episodio, solo donde quede natural.
  No uses otras etiquetas.

RESPONDÉ SOLO con un JSON válido con esta forma:
{{
  "titulo": "título del episodio, corto y atractivo (máx 70 caracteres)",
  "resumen": "2 o 3 frases que resuman el episodio",
  "noticias_usadas": ["ids de las noticias usadas, en orden"],
  "lineas": [{{"habla": "Morgan", "texto": "..."}}, {{"habla": "Ale", "texto": "..."}}]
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
    for campo in ("titulo", "lineas"):
        if not g.get(campo):
            raise ValueError(f"Falta el campo {campo}")
    for lista in ("lineas",):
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
