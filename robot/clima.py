"""Pronóstico del día con Open-Meteo (gratis, sin clave).

Ojo: el "código del día" de Open-Meteo es el PEOR momento del día (si llovizna 1 hora a la
noche, dice llovizna). Por eso describimos el cielo con la condición más común entre las
8 y las 20 horas, y la lluvia solo con la probabilidad real.
"""
from collections import Counter

import requests

from . import config

CODIGOS = {
    0: "despejado y con sol", 1: "mayormente soleado", 2: "parcialmente nublado",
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
                    "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "hourly": "weather_code,precipitation_probability",
                    "timezone": config.ZONA_HORARIA, "forecast_days": 1,
                },
                timeout=20,
            )
            r.raise_for_status()
            j = r.json()
            d, h = j["daily"], j["hourly"]
            horas = range(8, 21)  # de 8 a 20 hs
            codigos = [h["weather_code"][i] for i in horas]
            cielo = Counter(codigos).most_common(1)[0][0]
            prob = d["precipitation_probability_max"][0] or 0
            datos[ciudad] = {
                "maxima": round(d["temperature_2m_max"][0]),
                "minima": round(d["temperature_2m_min"][0]),
                "cielo_durante_el_dia": CODIGOS.get(cielo, "variable"),
                "probabilidad_de_lluvia": f"{prob}%",
                "instruccion": ("mencioná lluvia" if prob >= 50 else
                                "NO menciones lluvia ni llovizna"),
            }
        except Exception as e:
            print(f"  ! clima {ciudad}: {e}")
    return datos
