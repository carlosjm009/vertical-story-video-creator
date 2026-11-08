# Reddit Story Video Bot

Bot que convierte historias escritas en vídeos verticales (9:16, 1080×1920)
estilo "Reddit Stories" para TikTok / YouTube Shorts: narración con voz
sintética, gameplay de fondo y subtítulos palabra por palabra.

A pesar del nombre, **no descarga nada de Reddit**: las historias son archivos
`.txt` que tú colocas en `data/stories/`. La descarga automática solo se usa
para conseguir vídeos de gameplay de los canales de YouTube que configures.

La guía completa (instalación, configuración, uso y solución de problemas) está
en [GUIA_DE_USO.md](GUIA_DE_USO.md).

## Inicio rápido

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Instala también **FFmpeg** y añádelo al `PATH` (ImageMagick ya no hace falta) y,
para descargar gameplays de YouTube, **Deno** (deno.com).
Después:

```powershell
.\lanzar_gui.bat                       # interfaz gráfica
.\.venv\Scripts\python.exe run.py      # una ejecución desde la terminal
.\.venv\Scripts\python.exe run_scheduler.py   # ejecución automática cada 8 horas
```

Por defecto `PUBLISH_PLATFORM=local`: los vídeos se dejan en `assets/output/`
y no se sube nada. Para subirlos a YouTube mira `data/README.md`.

## Qué hace cada ejecución

1. Comprueba que FFmpeg está instalado y que la configuración es válida.
2. Toma la primera historia `.txt` pendiente de `data/stories/` (orden alfabético).
3. Se asegura de que hay un gameplay en `assets/gameplay/` (si no, descarga uno).
4. Genera la narración con `edge-tts`.
5. Reserva el siguiente tramo no usado del gameplay.
6. Transcribe el audio con Whisper, crea los subtítulos y monta el vídeo.
   Si dura más de ~60 s, lo divide en partes de ~55 s.
7. Publica (local o YouTube).
8. Mueve la historia a `data/stories/usadas/` y la anota en el historial.

Si falla el montaje, la historia **no** se mueve y el tramo de gameplay **no** se
consume, así que se puede reintentar sin perder nada.

## Estructura del proyecto

```
reddit_video_bot/
├── main.py                  # Orquestador del pipeline (devuelve código 1 si falla)
├── config.py                # Rutas, constantes, lectura del .env y validaciones
├── gui.py                   # Interfaz gráfica (Tkinter)
├── run.py                   # Entrada corta para ejecutar main.py
├── run_scheduler.py         # Programador: ejecuta ahora y luego cada 8 horas
├── lanzar_gui.bat           # Lanza la GUI con el entorno virtual
├── test_subtitles.py        # Prueba rápida del recorte de subtítulos
├── requirements.txt
├── .env.example
├── modules/
│   ├── story_loader.py      # Lee historias .txt y las archiva al terminar
│   ├── downloader.py        # Descarga de gameplays con yt-dlp
│   ├── tts.py               # Texto a voz (edge-tts, con reintentos)
│   ├── video_editor.py      # Fondo con memoria + montaje, subtítulos y división
│   └── publisher.py         # Publicación local o en YouTube
├── assets/
│   ├── audio/               # Narraciones MP3 generadas
│   ├── gameplay/            # Vídeos de fondo disponibles
│   ├── used_gameplays/      # Vídeos de fondo agotados
│   └── output/              # Vídeos finales
├── data/
│   ├── stories/             # Historias pendientes (.txt)
│   ├── stories/usadas/      # Historias ya procesadas
│   ├── channels.txt         # Canales de YouTube de los que bajar gameplays
│   ├── video_progress.json  # Hasta qué segundo se ha usado cada gameplay
│   ├── story_history.json   # Historial de historias procesadas
│   ├── used_posts.json      # Registro informativo de historias usadas
│   ├── published_videos.json# Resultado de cada intento de publicación
│   ├── downloaded_archive.txt # IDs de vídeos ya descargados (yt-dlp)
│   └── run_status.json      # Estado de la última ejecución
└── logs/                    # Un log por día (bot_AAAAMMDD.log)
```

## Decisiones de diseño

- **La carpeta es la fuente de verdad de las historias.** Si un `.txt` está en
  `data/stories/`, está pendiente; si está en `usadas/`, ya se procesó. Para
  repetir una historia basta con devolverla a `data/stories/` (o usar el botón
  "Mover a pendientes" de la GUI). `used_posts.json` solo es un registro.
- **El progreso del gameplay solo se confirma si el vídeo se genera.** Así una
  ejecución fallida no "quema" tramos de fondo.
- **Estado en archivos JSON.** Es simple y suficiente para un proceso único. Si
  algún día hay varios procesos a la vez, convendría pasar a SQLite.
- **Pipeline secuencial en `main.py`.** Es fácil de depurar. Alternativa: una
  cola de tareas (Celery/RQ), innecesaria para este uso.
- **Configuración en `.env`.** La GUI lo edita y los cambios se aplican en la
  siguiente ejecución.

## Notas

- Whisper usa PyTorch; con una GPU compatible la transcripción es más rápida,
  pero en CPU solo tarda unas decenas de segundos.
- Lo más lento es codificar el vídeo en CPU: un vídeo de ~2,5 minutos tardó unos
  18 minutos sin GPU. El vídeo final sale a 30 fps.
- Mantén `yt-dlp` y `edge-tts` actualizados; si fallan la descarga o la voz,
  actualizarlos suele ser la solución.
- La primera ejecución descarga el modelo de Whisper (`base`).
- Usa solo vídeos de gameplay que tengas derecho a utilizar.
