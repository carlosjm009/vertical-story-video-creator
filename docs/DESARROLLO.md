# Documentación para desarrolladores

Cómo está hecho el proyecto. Para usarlo, mira [GUIA_DE_USO.md](../GUIA_DE_USO.md); para lo que
queda por hacer, [ROADMAP.md](../ROADMAP.md).

## Flujo del pipeline

`main.py` ejecuta las fases en orden y devuelve el código de salida `0` si todo fue bien, `1` si
falló alguna y `3` si ya hay otra ejecución en curso (así el programador y la interfaz lo saben de
verdad):

```
historia (.txt) → gameplay disponible → voz (edge-tts) → tramo de fondo
   → transcripción (palabra a palabra) → montaje + subtítulos → troceado → publicación
   → historia a usadas/
```

La memoria del gameplay (`video_progress.json`) solo se confirma cuando el vídeo se ha generado con
éxito, y la historia solo se mueve a `usadas/` después de eso. Por eso un fallo a mitad no "quema"
ni historias ni tramos.

Con el candado todavía tomado, al terminar cada ciclo (salga bien o mal) `main.py` llama a
`archive_used_files` (`modules/cleanup.py`): mueve a `assets/usadas/` los audios, los maestros
huérfanos de más de 1 día y lo de `assets/tmp/` de más de 1 día. No borra nada: el usuario decide
cuándo vaciar `usadas/` desde la GUI. Los vídeos finales solo pasan a `usadas/` al marcarlos como
subidos. Un fallo aquí solo se registra y no cambia el código de salida.

## Configuración en procesos hijos

La GUI y `run_scheduler.py` cargan `config.py` al arrancar, pero cada ciclo ejecuta `main.py` en un
subproceso. `config.subprocess_environment()` quita del entorno heredado las claves que se
atribuyeron al `.env`; así el subproceso vuelve a cargar el archivo vigente, aunque una clave se haya
borrado o comentado desde que se abrió la GUI o el programador. Las variables externas al archivo se
conservan y mantienen prioridad. Las opciones que necesita el propio programador
(`SCHEDULER_HOURS`, `SCHEDULER_TIMEOUT_HOURS` y `NOTIFY_WEBHOOK_URL`) se leen al iniciar ese proceso y
requieren reiniciarlo para actualizarse.

## Estructura del repositorio

```
vertical-story-video-creator/
├── main.py                       # Orquestador del pipeline
├── config.py                     # Rutas, constantes, lectura del .env y validaciones
├── gui.py                        # Interfaz gráfica (Tkinter)
├── run.py                        # Entrada corta para ejecutar main.py
├── run_scheduler.py              # Programador (bucle, --once, --now)
├── instalar_tarea_programada.ps1 # Registra el programador como tarea de Windows
├── lanzar_gui.bat                # Lanza la interfaz con el entorno virtual
├── test_subtitles.py             # Prueba visual del recorte de subtítulos
├── probar_etiqueta_partes.py     # Prueba visual de la etiqueta de las partes (título + Parte X/Y)
├── requirements.txt              # Dependencias (con rangos)
├── requirements.lock.txt         # Versiones exactas que funcionaron
├── .env.example                  # Plantilla de configuración
├── README.md · GUIA_DE_USO.md · ROADMAP.md · LICENSE · THIRD_PARTY_NOTICES.md
├── docs/DESARROLLO.md            # Este documento
├── modules/
│   ├── story_loader.py           # Lee historias .txt y las archiva al terminar
│   ├── text_utils.py             # Título/cuerpo y limpieza de emojis y Markdown (lógica pura)
│   ├── tts.py                    # Texto a voz (edge-tts, con reintentos)
│   ├── downloader.py             # Descarga de gameplays con yt-dlp
│   ├── transcriber.py            # Transcripción palabra a palabra (faster-whisper / openai-whisper)
│   ├── splitting.py              # Decide el troceado y los cortes (lógica pura)
│   ├── video_editor.py           # Fondo con memoria, montaje, subtítulos y troceado con ffmpeg
│   ├── publisher.py              # Publicación local o en YouTube
│   ├── pipeline_lock.py          # Bloqueo entre procesos para una sola ejecución de vídeo
│   ├── cleanup.py                # Archivo de lo usado en assets/usadas/ (lógica por carpetas)
│   └── notifier.py               # Avisos: notificación de Windows y webhook
├── tests/                        # Tests unitarios (unittest)
├── assets/                       # Audio, gameplays y vídeos finales (no se versiona)
├── data/                         # Estado y datos de ejecución (no se versiona)
└── logs/                         # Un log por día (no se versiona)
```

## Módulos

| Módulo | Responsabilidad | Dependencias pesadas |
|---|---|---|
| `config.py` | Rutas absolutas, variables del `.env`, validaciones, `save_env_config`, entorno limpio para subprocesos | `python-dotenv` |
| `story_loader.py` | Elegir la siguiente historia, archivarla y registrar su uso | no |
| `text_utils.py` | `split_title_and_body`, `clean_text_for_tts`, `title_from_filename` | no |
| `tts.py` | Audio con `edge-tts` (3 intentos) y limpieza del texto | `edge-tts` |
| `downloader.py` | Gameplays desde canales con `yt-dlp` | `yt-dlp` |
| `transcriber.py` | `transcribe_words`: lista de `{word, start, end}` con el primer backend disponible | `faster-whisper` u `openai-whisper` |
| `splitting.py` | `sentence_end_times`, `compute_split_ranges`, `part_label`, `part_title_lines` | no |
| `video_editor.py` | Selección del tramo, render de MoviePy y troceado con ffmpeg | `moviepy`, `Pillow` |
| `publisher.py` | `publish_video` (local o YouTube), historial de intentos | Google API (solo si se usa) |
| `notifier.py` | `notify`: log, notificación de Windows y webhook; nunca lanza excepciones | no |
| `pipeline_lock.py` | Bloqueo del sistema operativo sobre `data/pipeline.lock` | no |
| `cleanup.py` | `archive_used_files`: mueve a `assets/usadas/` audios, maestros huérfanos y temporales; el usuario decide cuándo borrar | no |

### Licencias de las dependencias de Python

| Paquete | Licencia | ¿Uso comercial cerrado? | Notas |
|---------|----------|-------------------------|-------|
| `moviepy` | MIT | ✅ Sí | — |
| `Pillow` | HPND | ✅ Sí | — |
| `edge-tts` | MIT | ✅ Sí | Usa servicio de voz de Microsoft (datos salen del PC) |
| `faster-whisper` | MIT | ✅ Sí | Descarga modelos de Whisper la primera vez |
| `yt-dlp` | Unlicense | ✅ Sí | Para YouTube; puede requerir Deno |
| `python-dotenv` | BSD | ✅ Sí | — |
| `google-api-python-client` | Apache 2.0 | ✅ Sí | Solo para YouTube |
| `google-auth-oauthlib` | Apache 2.0 | ✅ Sí | Solo para YouTube |
| `google-auth-httplib2` | Apache 2.0 | ✅ Sí | Solo para YouTube |
| `tkinter` (estándar) | PSF | ✅ Sí | Interfaz gráfica |
| `av` (PyAV) | BSD-3-Clause; la wheel incluye libx264 y libx265 (GPL) | ⚠️ Riesgo | No incluir la wheel actual en un instalador cerrado sin resolverlo |

**FFmpeg:** GPL/LGPL según la compilación. La app exige `ffmpeg` en el `PATH`, y MoviePy y el troceado usan el que trae `imageio-ffmpeg`: revisa su licencia antes de meterlo en un instalador/.exe.

**Convención:** la lógica que se puede probar sin ffmpeg, Whisper ni red vive en módulos "puros"
(`text_utils.py`, `splitting.py`) y tiene tests.

## Estado en archivos

Todo el estado es JSON o texto en `data/`. Es simple y suficiente para un único proceso; si algún día
hay varios a la vez convendría pasar a SQLite. El listado de archivos está en la
[guía de uso](../GUIA_DE_USO.md#9-carpetas-y-archivos-de-estado). Las escrituras de `run_status.json`
y `scheduler_state.json` son atómicas (archivo temporal + `os.replace`).

## Decisiones de diseño

- **La carpeta es la fuente de verdad de las historias.** `data/stories/` = pendientes y `usadas/` =
  procesadas; los JSON son solo registros.
- **El progreso del gameplay se confirma solo si el vídeo se genera.**
- **Pipeline secuencial en `main.py`.** Fácil de depurar. Una cola de tareas (Celery/RQ) sería
  excesiva para este uso.
- **Una ejecución de vídeo a la vez.** `PipelineLock` usa el bloqueo del sistema operativo sobre
  `data/pipeline.lock`, que se libera al acabar o matar el proceso; así GUI, terminal y programador
  no pueden procesar la misma historia ni el mismo tramo a la vez.
- **El troceado usa ffmpeg directamente**, no MoviePy: escribir varios subclips del mismo clip padre
  en un bucle pierde el proceso interno de ffmpeg ('NoneType' object has no attribute 'stdout').
- **Subtítulos con altura de caja fija** (`SUBTITLE_BOX_HEIGHT`): con la altura automática de
  MoviePy 2.x y Pillow ≥ 10, las letras con descendente (p, y, q, g, j) se recortan.
- **El pipeline corre en un subproceso** (GUI y programador). Así se puede cancelar matando todo el
  árbol de procesos, incluido ffmpeg.
- **Dos transcriptores** con el mismo formato de salida: el ligero (`faster-whisper`) y el clásico
  (`openai-whisper`) como respaldo.
- **Los fallos de un transcriptor se registran con el traceback completo** (`exc_info=True` en
  `transcriber.py`). Sin él, el fallo de `faster-whisper` con PyAV 19 (`metadata_errors`) pasaba por un
  simple aviso y el bot seguía con el respaldo sin que se supiera por qué; por eso `requirements.txt` fija
  `av<16`.
- **No se borra nada automáticamente.** Al terminar cada ciclo se mueve a `assets/usadas/` lo que
  ya no hace falta (audios, maestros huérfanos de más de 1 día y temporales de más de 1 día);
  los vídeos finales solo pasan a `usadas/` cuando el usuario los marca como subidos. La GUI
  muestra cuánto ocupa `usadas/`, permite abrirla y vaciarla con confirmación, y deja seleccionar
  varios vídeos finales para moverlos a `usadas/videos/`. Al terminar el pipeline actualiza el
  resumen y la lista. La pestaña Archivos usa desplazamiento vertical; la ventana principal abre en
  900×650 y tiene un mínimo de 800×550. La lógica de archivo vive en `modules/cleanup.py` y se llama
  desde `main.py` con el candado tomado.
- **Configuración en `.env`.** La interfaz solo edita una parte; el resto, a mano. Cada proceso hijo
  elimina del entorno heredado las variables atribuidas al `.env` antes de arrancar, de forma que
  relee el archivo actual en cada ciclo y no conserva valores borrados o comentados. Las variables
  externas al `.env` se preservan. Las opciones de planificación que el programador necesita durante
  su vida útil requieren reinicio.

## Algoritmo de troceado (`splitting.compute_split_ranges`)

1. Si la duración ≤ `single_max`, un solo tramo.
2. `n = max(2, ceil(duración / part_max))` partes. Si `part_min` no cabe (`part_min * n > duración`),
   se rebaja a `duración / n`.
3. Para cada corte, se calcula el rango válido `[lower, upper]` que deja a esta parte y a las
   restantes dentro de `[part_min, part_max]`, y el punto equilibrado `target`.
4. Se elige el final de frase (+ `pad` de 0,15 s) dentro del rango más cercano a `target`; si no hay,
   el propio `target` recortado al rango.

Los finales de frase salen de `sentence_end_times`: palabras de la transcripción que acaban en `.`,
`!`, `?` o `…`, ignorando comillas y paréntesis de cierre.

## Programador (`run_scheduler.py`)

- **Estado:** `data/scheduler_state.json` con `last_run_at`, `last_status`, `consecutive_failures` y
  `no_stories_notified` (para avisar una sola vez). Se decide si toca con `_is_due`.
- **Bloqueos:** `data/scheduler.lock` con el PID evita dos programadores; se considera vivo si se
  modificó hace menos de 300 s y el ciclo en curso lo renueva mientras espera. Por separado,
  `data/pipeline.lock` usa el bloqueo del sistema operativo y garantiza una sola ejecución de vídeo
  entre el programador, la GUI y `run.py`. Si el pipeline está ocupado, el programador espera sin
  contar el ciclo como fallo ni modificar su estado.
- **Timeout:** si el pipeline supera `SCHEDULER_TIMEOUT_HOURS`, se mata con `taskkill /T /F` y se deja
  `run_status.json` en `failed` / `timeout`.
- **Relanzado:** si no se ejecuta con el Python de `.venv`, se relanza con él para que `config.py`
  encuentre `python-dotenv`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m compileall -q .
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

Siempre con el Python del entorno virtual: `config.py` necesita `python-dotenv`.

| Archivo | Qué cubre |
|---|---|
| `test_text_utils.py` | Título/cuerpo, emojis, marcas de Markdown y título a partir del nombre de archivo |
| `test_splitting.py` | Reparto en partes y cortes en final de frase |
| `test_story_loader.py` | Elegir la siguiente historia, título generado, codificaciones, archivado sin sobrescribir e historial |
| `test_scheduler.py` | `_is_due`, `_next_run_text` y `check_and_run` (con pipeline ocupado, avisos y estado simulados) |
| `test_config.py` | `validate_backend_settings`, lectura de variables, `save_env_config` y preparación del entorno hijo sin perder variables externas (sobre directorios/entornos temporales) |
| `test_cleanup.py` | Qué se archiva y qué se respeta (audios, maestros, vídeos finales, temporales, enlaces simbólicos), y el vaciado confirmado de `usadas/`; sobre carpetas temporales |
| `test_pipeline_lock.py` | Exclusión entre procesos, información del dueño y liberación automática al morir el proceso que tenía el candado |

Todos trabajan sobre carpetas temporales o con las funciones externas simuladas: no tocan `data/`
ni el `.env` real. `test_pipeline_lock.py` lanza un proceso temporal para comprobar que el sistema
libera el candado al terminar. **No** cubren el montaje de vídeo, la voz, las descargas ni la
publicación (necesitan ffmpeg o red), ni un ciclo completo del programador.

## Limitaciones conocidas

- Solo Windows (`os.startfile`, `taskkill`, notificaciones de PowerShell, rutas de fuentes).
- El render con MoviePy es lento: entre 6 y 9 s de proceso por segundo de vídeo en CPU (≈25 min para
  170 s y ≈52 min para 470 s con `veryfast`). El cuello de botella es MoviePy, no x264; la alternativa
  (ffmpeg directo, P3c) está en el ROADMAP.
- `edge-tts` usa un servicio no oficial y puede fallar o cambiar.
- La subida a YouTube fija la privacidad en `unlisted`.

## Contribuir

- Los comentarios y mensajes de usuario están en español.
- Mantén la lógica pura fuera de los módulos que importan MoviePy, Whisper o `config.py`, y añade tests.
- Ejecuta `compileall` y los tests antes de abrir una propuesta de cambios.
- Todo el código se distribuye bajo MIT ([LICENSE](../LICENSE)): al enviar cambios aceptas que se
  publiquen con esa licencia. Si añades una dependencia, comprueba que su licencia es compatible y anótala
  en [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- No subas `.env`, `data/` ni credenciales. El `.gitignore` está pensado para evitarlo, pero revisa
  `git status` antes de cada commit. Si algo se cuela en el historial, hay que reescribirlo con
  `git filter-repo` y forzar el push (el 22/11 se hizo así con dos PDF; el procedimiento está en la
  sección 2 del ROADMAP). Cambia todos los hashes y conviene hacer antes una copia `--mirror`.

## Distribución como ejecutable

Está planificada pero no existe aún: los obstáculos y las fases están en la
[sección 5 del ROADMAP](../ROADMAP.md#5-plan-para-convertirlo-en-exe).
