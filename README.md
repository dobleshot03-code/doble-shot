# ☕ Doble Shot: Ponete al día

Robot que todos los días, a las **4:15 de Uruguay**, arma solo un noticiero de 5 minutos con Morgan y Ale y lo publica en Spotify. Además manda por Telegram el video para TikTok.

## Cómo funciona
1. Junta las noticias de las últimas 30 horas (tecnología, internacionales y chisme) desde feeds RSS.
2. Trae el clima de Montevideo y Buenos Aires.
3. Gemini escribe el guion: tecnología primero, 3 internacionales y el chisme al final. No repite noticias de días anteriores.
4. Genera el audio con dos voces. Si Gemini falla, usa voces de respaldo gratis con acento uruguayo.
5. Publica el episodio en el feed: `https://dobleshot03-code.github.io/doble-shot/feed.xml`
6. Manda a Telegram el video vertical y el texto del posteo.

## Claves (Settings → Secrets and variables → Actions)
| Secret | Qué es |
|---|---|
| `GEMINI_API_KEY` | Clave de aistudio.google.com |
| `TELEGRAM_BOT_TOKEN` | Token que da @BotFather |
| `TELEGRAM_CHAT_ID` | Tu número de chat con el bot |

| Variable | Qué es |
|---|---|
| `PODCAST_EMAIL` | Gmail donde Spotify manda el código de verificación |

## Generar un episodio a mano
Pestaña **Actions → Episodio diario → Run workflow**.

## Cambiar cosas
| Quiero cambiar… | Archivo |
|---|---|
| La portada | Subí una imagen cuadrada a `docs/` (PNG o JPG). El robot arma `portada.jpg` solo. Si querés reemplazarla, borrá `docs/portada.jpg` y subí la nueva. |
| El estilo del guion | `robot/guion.py`, en el bloque `ESTILO` |
| Las fuentes de noticias | `robot/config.py`, en `FUENTES` |
| Las voces | `robot/config.py`, en `VOZ_GEMINI` (opciones: Charon, Puck, Fenrir, Kore, Aoede, Leda) |
| La hora | `.github/workflows/episodio.yml`, en `cron` (hora UTC = Uruguay + 3) |

## Bueno saber
- **Costo:** $0. GitHub es gratis en repositorios públicos y Gemini tiene un nivel gratuito.
- **Si un día falla:** te llega un aviso a Telegram y al día siguiente vuelve a intentar solo.
- **Voces:** el podcast aclara en la descripción que las voces son generadas con inteligencia artificial.
