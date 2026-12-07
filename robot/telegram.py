"""Avisos por Telegram: video para TikTok cada mañana, o alerta si algo falla."""
import json
import sys

import requests

from . import config

API = "https://api.telegram.org/bot{token}/{metodo}"


def _activo() -> bool:
    return bool(config.TELEGRAM_TOKEN and config.TELEGRAM_CHAT_ID)


def mensaje(texto: str):
    if not _activo():
        print("Telegram no configurado; mensaje:\n" + texto)
        return
    r = requests.post(API.format(token=config.TELEGRAM_TOKEN, metodo="sendMessage"),
                      data={"chat_id": config.TELEGRAM_CHAT_ID, "text": texto,
                            "disable_web_page_preview": "true"}, timeout=60)
    r.raise_for_status()


def video(ruta, leyenda: str):
    if not _activo():
        print(f"Telegram no configurado; video en {ruta}")
        return
    with open(ruta, "rb") as f:
        r = requests.post(API.format(token=config.TELEGRAM_TOKEN, metodo="sendVideo"),
                          data={"chat_id": config.TELEGRAM_CHAT_ID,
                                "caption": leyenda[:1000], "supports_streaming": "true"},
                          files={"video": ("dobleshot.mp4", f, "video/mp4")}, timeout=300)
    r.raise_for_status()


def enviar_del_dia():
    meta = json.loads((config.SALIDA / "meta.json").read_text(encoding="utf-8"))
    minutos = int(meta["duracion"] // 60)
    mensaje(f"✅ Podcast publicado: {meta['titulo']} ({minutos} min). "
            f"En Spotify aparece en unos minutos.")
    if (config.SALIDA / "tiktok.mp4").exists():
        video(config.SALIDA / "tiktok.mp4", "☀️ Video de la mañana")
        mensaje(meta["tiktok_caption"])
    else:
        mensaje("⏭️ Hoy no hay video de la mañana: Gemini no tenía voces naturales disponibles.")
    if meta.get("motor_voz") != "gemini":
        mensaje(f"⚠️ Hoy el episodio salió con las voces de respaldo ({meta['motor_voz']}).")


def enviar_tarde():
    if not (config.SALIDA / "tarde.json").exists():
        return  # el video se salteó (ya se avisó)
    meta = json.loads((config.SALIDA / "tarde.json").read_text(encoding="utf-8"))
    video(config.SALIDA / "tarde.mp4", "🌇 Video de la tarde")
    mensaje(meta["caption"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--error":
        que = sys.argv[2] if len(sys.argv) > 2 else "el episodio del podcast"
        mensaje(f"⚠️ Doble Shot: hoy falló {que}. "
                "Avisame (a Claude) y lo revisamos; el detalle está en la pestaña Actions "
                "del repositorio. Mañana el robot vuelve a intentar solo.")
    elif len(sys.argv) > 1 and sys.argv[1] == "--tarde":
        enviar_tarde()
    else:
        enviar_del_dia()
