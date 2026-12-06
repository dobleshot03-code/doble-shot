"""Pronóstico del día con Open-Meteo (gratis, sin clave)."""
import requests

from . import config

CODIGOS = {
    0: "despejado", 1: "mayormente despejado", 2: "parcialmente nublado",
    3: "nublado", 45: "con niebla", 48: "con niebla",
    51: "con llovizna", 53: "con llovizna", 55: "con llovizna",
    61: "con lluvia débil", 63: "con lluvia", 65: "con lluvia fuerte",
    80: "con chaparrones", 81: "con chaparrones", 82: "con chaparrones fuertes",
    95: "con tormentas", 96: "con tormentas y granizo", 99: "con tormentas y granizo",
}


def pronostico() -> dict:
    datos = {}
    for ciudad, (lat, lon) in config.CIUDADES.items():
        try:
            r = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat, "longitude": lon,
                    "daily": "temperature_2m_max,temperature_2m_min,"
                             "precipitation_probability_max,weather_code",
                    "timezone": config.ZONA_HORARIA, "forecast_days": 1,
                },
                timeout=20,
            )
            r.raise_for_status()
            d = r.json()["daily"]
            datos[ciudad] = {
                "maxima": round(d["temperature_2m_max"][0]),
                "minima": round(d["temperature_2m_min"][0]),
                "lluvia_pct": d["precipitation_probability_max"][0],
                "cielo": CODIGOS.get(d["weather_code"][0], "variable"),
            }
        except Exception as e:
            print(f"  ! clima {ciudad}: {e}")
    return datos
