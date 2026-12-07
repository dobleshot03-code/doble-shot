"""Video de la tarde para TikTok/Reels: la noticia más llamativa del día, en 30-40 segundos.

No publica nada en Spotify: solo arma el video y lo manda por Telegram.
"""
import json
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config, fuentes, video, voz
from .main import DIAS, MESES, HISTORIAL

PROMPT = """
Sos el equipo de redes de "Doble Shot: Ponete al día", un podcast de noticias. Armá un video
corto para TikTok/Reels de la TARDE, pensado para volverse viral.

- Elegí UNA sola noticia: la más llamativa, curiosa o comentable de las candidatas
  (preferí tecnología, IA, internet, celebridades o algo insólito). Que NO sea ninguna de
  las ya contadas a la mañana (lista abajo). Evitá muertes y tragedias.
- "lineas": diálogo entre Morgan (hombre) y Ale (mujer), 70 a 100 palabras (30-40 s), en
  español rioplatense con voseo. La PRIMERA frase es un gancho fuerte (pregunta o dato que
  sorprenda, sin saludar). Explicá la noticia rápido y por qué importa. Cerrá con una
  pregunta al público para que comente. Solo hechos de la noticia candidata, sin inventar.
- "titulares": 3 frases MUY cortas (máximo 6 palabras) para mostrar en pantalla.
- "caption": máximo 220 caracteres: frase gancho + pregunta + 5 o 6 hashtags.
- "noticia_id": el id de la noticia elegida.

Respondé SOLO con JSON: {"noticia_id": "...", "lineas": [{"habla": "Ale", "texto": "..."}],
"titulares": ["...", "...", "..."], "caption": "..."}
"""


def main():
    from google import genai
    from google.genai import types

    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    fecha_txt = f"{DIAS[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]}"
    config.SALIDA.mkdir(parents=True, exist_ok=True)
    historial = json.loads(HISTORIAL.read_text(encoding="utf-8")) if HISTORIAL.exists() else []
    manana = [t for h in historial[-1:] for t in h.get("temas", [])]

    noticias = fuentes.juntar()
    bloques = [PROMPT, "YA CONTADAS A LA MAÑANA:\n- " + ("\n- ".join(manana) or "(ninguna)")]
    for cat in ("tecnologia", "chisme", "internacional", "uruguay", "argentina"):
        for n in noticias.get(cat, [])[:30]:
            bloques.append(f"[{n['id']}] ({n['fuente']}) {n['titulo']} — {n['resumen']}")

    cliente = genai.Client(api_key=config.GEMINI_API_KEY)
    for intento in range(3):
        try:
            resp = cliente.models.generate_content(
                model=config.MODELO_TEXTO, contents="\n".join(bloques),
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0.9))
            g = json.loads(resp.text)
            lineas = [{"habla": l["habla"] if l.get("habla") in config.CONDUCTORES else "Ale",
                       "texto": l["texto"].replace("*", "").strip()}
                      for l in g["lineas"] if l.get("texto", "").strip()]
            if lineas and g.get("caption"):
                break
        except Exception as e:
            print(f"  ! intento {intento + 1}: {e}")
            time.sleep(15)
    else:
        raise RuntimeError("Gemini no pudo escribir el video de la tarde")

    audio = config.SALIDA / "tarde.mp3"
    try:
        motor = voz.sintetizar(lineas, audio, permitir_respaldo=False)
    except Exception as e:
        from . import telegram
        telegram.mensaje("⏭️ Hoy no hay video de la tarde: Gemini no tenía voces naturales "
                         "disponibles.")
        print(f"Salteado: {e}")
        raise SystemExit(0)
    video.armar(g.get("titulares") or ["Lo más comentado del día"], audio,
                config.DOCS / "portada.jpg", config.SALIDA / "tarde.mp4",
                voz.duracion(audio), fecha_txt, pie="Escuchanos en Spotify")
    (config.SALIDA / "tarde.json").write_text(
        json.dumps({"caption": g["caption"], "motor_voz": motor}, ensure_ascii=False),
        encoding="utf-8")
    print(f"Listo: video de la tarde ({motor})")


if __name__ == "__main__":
    main()
