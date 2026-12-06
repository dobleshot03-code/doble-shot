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
    video(config.SALIDA / "tiktok.mp4", "🎬 Video para TikTok de hoy")
    mensaje("📋 Texto para el posteo (copiá y pegá):\n\n" + meta["tiktok_caption"])
    mensaje(f"☕ Episodio publicado: {meta['titulo']}\n"
            f"Duración: {int(meta['duracion'] // 60)} min {int(meta['duracion'] % 60)} s · "
            f"Voz: {meta['motor_voz']}\n"
            f"Spotify lo toma del feed en unos minutos.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--error":
        mensaje("⚠️ Doble Shot: hoy el episodio no se pudo generar. "
                "Revisá la pestaña Actions del repositorio para ver el detalle. "
                "El robot vuelve a intentar mañana a la misma hora.")
    else:
        enviar_del_dia()
