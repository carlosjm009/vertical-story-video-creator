# Guía de uso

Manual de usuario de **Vertical Story Video Creator**. Para la estructura interna del código mira
[docs/DESARROLLO.md](docs/DESARROLLO.md) y para lo que viene después, [ROADMAP.md](ROADMAP.md).

El estilo se inspira en las "historias de Reddit", pero la aplicación no descarga nada de Reddit:
procesa archivos de texto locales. La descarga automática se usa solo para obtener vídeos de
gameplay de los canales de YouTube que configures.

**Índice:**
[1. Qué hace](#1-qué-hace-la-aplicación) ·
[2. Requisitos](#2-requisitos) ·
[3. Instalación](#3-instalación-en-windows) ·
[4. Entradas](#4-preparar-las-entradas) ·
[5. Configuración](#5-configuración) ·
[6. Ejecutar](#6-ejecutar-la-aplicación) ·
[7. Troceado](#7-cómo-se-trocean-los-vídeos) ·
[8. YouTube](#8-publicar-en-youtube) ·
[9. Archivos](#9-carpetas-y-archivos-de-estado) ·
[10. Problemas](#10-solución-de-problemas)

---

## 1. Qué hace la aplicación

Convierte una historia local en uno o varios vídeos verticales:

1. Comprueba que FFmpeg está disponible y que la configuración es válida.
2. Busca la primera historia `.txt` pendiente en `data/stories/`, por orden alfabético. Si no hay
   ninguna, se detiene sin descargar nada.
3. Comprueba que hay gameplays en `assets/gameplay/`. Si no hay, intenta descargar uno de los
   canales escritos en `data/channels.txt`.
4. Genera la narración en MP3 con `edge-tts` (sin emojis, con hasta 3 intentos si el servicio
   falla puntualmente).
5. Reserva el siguiente tramo no usado de un gameplay, usando `data/video_progress.json` como
   memoria.
6. Transcribe la narración palabra por palabra (con `faster-whisper` si está instalado y, si no,
   con `openai-whisper`) y crea los subtítulos.
7. Monta el vídeo en formato vertical 1080 × 1920 a 30 fps. Si dura más de
   `SINGLE_VIDEO_MAX_SECONDS` (90 s por defecto) lo divide en partes
   ([sección 7](#7-cómo-se-trocean-los-vídeos)).
8. Publica: en modo `local` solo registra la ruta del archivo; en modo `youtube` sube cada parte.
9. Mueve la historia a `data/stories/usadas/` y la anota en el historial.
10. Al terminar, mueve a `assets/usadas/` los audios, los maestros huérfanos y los temporales antiguos;
    no se borra nada automáticamente ([sección 9](#9-carpetas-y-archivos-de-estado)).

Los registros diarios se escriben en `logs/`. El estado de la última ejecución se guarda en
`data/run_status.json` (`running`, `completed`, `failed` o `cancelled`).

### Cómo se decide qué historias están pendientes

La carpeta es la fuente de verdad:

- Un `.txt` en `data/stories/` está **pendiente** y se procesará.
- Un `.txt` en `data/stories/usadas/` ya se **procesó**.
- Para repetir una historia, devuelve su archivo a `data/stories/` o usa el botón **Mover a
  pendientes** de la interfaz.
- Si al archivar ya existe un archivo con el mismo nombre en `usadas/`, no se sobrescribe: el nuevo
  se guarda con la fecha y hora añadidas al nombre.
- `data/used_posts.json` y `data/story_history.json` son solo registros. Borrarlos o editarlos
  **no** cambia qué historias se procesan.

### Si algo falla

- Si falla el audio, el fondo o el montaje, la historia **no** se mueve a `usadas/` y el tramo de
  gameplay **no** se consume: puedes volver a ejecutar sin perder nada.
- Si el vídeo se genera pero falla la **publicación**, el vídeo queda en `assets/output/`, la
  historia se da por usada (para no gastar otro tramo de gameplay regenerándola) y la ejecución se
  marca como fallida. El motivo queda en el log y en `data/published_videos.json`.
- Si no se puede mover la historia a `usadas/` (por ejemplo, porque la tienes abierta en otro
  programa), la ejecución también se marca como fallida: ciérrala o se repetirá.

---

## 2. Requisitos

- Windows y Python 3.10 o posterior (con Tkinter, que viene con el instalador oficial).
- FFmpeg instalado y disponible en el `PATH`.
- Para descargar gameplays de YouTube, `yt-dlp` necesita un entorno JavaScript: instala **Deno**
  ([deno.com](https://deno.com)) y reinicia la consola. Sin él, YouTube puede ocultar formatos de
  vídeo y la descarga falla. Si copias tus propios vídeos a `assets/gameplay/`, no lo necesitas.
- Conexión a Internet para `edge-tts`, las descargas de YouTube y la descarga inicial del modelo de
  Whisper.
- Espacio libre en disco: cada historia genera vídeos de 100 a 200 MB. Al terminar cada ciclo se
  mueven a `assets/usadas/` los audios, los maestros huérfanos y los temporales; nada se borra solo.
  Tú decides cuándo vaciar `usadas/` desde la GUI. Los vídeos finales de `assets/output/` no se
  tocan salvo que los marques como subidos.

---

## 3. Instalación en Windows

Abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**Instala siempre los paquetes con el Python del entorno virtual** (`.\.venv\Scripts\python.exe -m pip
...`). Un `pip install` a secas puede instalarlos en el Python global y el bot no los verá.

Instala FFmpeg por separado y cierra y vuelve a abrir la consola después de añadir su carpeta al
`PATH`.

### Transcriptor

`requirements.txt` incluye `faster-whisper`, que es el que se usa por defecto: es más ligero y no
necesita PyTorch. Si prefieres `openai-whisper`, quita `faster-whisper` y descomenta `openai-whisper`
y `torch` en `requirements.txt`. El bot usa el que encuentre instalado. La primera ejecución descarga
el modelo `base` (unos 140 MB).

### Versiones exactas

`requirements.lock.txt` guarda las versiones que han funcionado en el equipo del autor
(`pip install -r requirements.lock.txt`).

---

## 4. Preparar las entradas

### Historias

Coloca un archivo `.txt` por historia dentro de `data/stories/`:

```text
Título de la historia

Texto completo de la historia. Puede ocupar varios párrafos.
```

- La **primera línea** es el título y se narra antes del cuerpo, con una pequeña pausa.
- Si no hay cuerpo aparte, o si la primera línea tiene **más de 150 caracteres** (suele ser el primer
  párrafo pegado sin título), el bot entiende que todo el archivo es el cuerpo y usa el **nombre del
  archivo** como título (`historia_01.txt` → "Historia 01"). Ese título sirve para nombrar y publicar
  el vídeo, pero **no se narra**.
- Los **emojis, los símbolos decorativos y las marcas de Markdown se quitan** antes de generar la voz
  (`**negrita**`, `*cursiva*`, `# títulos`, viñetas `- `, citas `>`, enlaces y líneas `---`). El
  título de publicación también sale sin esas marcas (`- **Parte 2:** X` → `Parte 2: X`), pero conserva
  los emojis.
- Guarda los archivos en UTF-8. Si uno está en Windows-1252 se lee igualmente, con un aviso.
- El **nombre del archivo decide el orden** (alfabético, sin distinguir mayúsculas). Para una historia
  en varias partes, usa `historia parte 1.txt`, `historia parte 2.txt`...

También puedes crear, editar, borrar, restaurar y consultar historias desde la pestaña **Historias**
de la interfaz. Al guardar una historia nueva, la aplicación crea el nombre del archivo a partir del
título. Al **editar** una historia existente su nombre no cambia, para no alterar el orden.
Ten en cuenta que, si editas desde la interfaz una historia con título generado, al guardar ese
título pasa a ser su primera línea y **se narrará** a partir de entonces.

### Vídeos de fondo

Puedes copiar vídeos `.mp4`, `.mov`, `.avi` o `.webm` a `assets/gameplay/`. Cuando esa carpeta está
vacía, el bot lee las URL de canal de YouTube de `data/channels.txt` (una por línea; las líneas que
empiezan por `#` se ignoran) y descarga un vídeo nuevo con `yt-dlp`, a 1080 p de lado menor como
máximo. `data/downloaded_archive.txt` evita descargar los mismos vídeos otra vez, y los fragmentos
sueltos que deja `yt-dlp` si se interrumpe una descarga (`ID.f137.mp4`) se ignoran.

Para elegir el tramo, se usa el primer gameplay (por nombre) al que le quede metraje suficiente para
toda la narración. Si ninguno lo tiene, se usa el que más conserve y el fondo se repite en bucle. Los
gameplays agotados se mueven a `assets/used_gameplays/` y, si no queda ninguno, se intenta descargar
otro.

Usa únicamente vídeos que tengas derecho a utilizar.

---

## 5. Configuración

El archivo `.env` (copia de `.env.example`) controla estas opciones. Los cambios se aplican en la
**siguiente** ejecución, no en una que esté en curso. La excepción son `SCHEDULER_HOURS`,
`SCHEDULER_TIMEOUT_HOURS` y `NOTIFY_WEBHOOK_URL`: un programador abierto los lee al arrancar, así que
hay que reiniciarlo.

La GUI y el programador inician cada ciclo de `main.py` en un proceso nuevo. Antes de iniciarlo,
retiran del entorno heredado las variables que procedían del `.env`; así el proceso nuevo vuelve a
leer el archivo actual y también respeta las variables que hayas borrado o comentado. Las variables
definidas fuera del `.env` (por ejemplo, en Windows) se conservan y mantienen prioridad. Por tanto,
puedes editar el `.env` con la GUI o el programador abiertos y los cambios de configuración del
pipeline se aplicarán en el siguiente ciclo.

| Variable | Por defecto | Qué hace |
|---|---|---|
| `PUBLISH_PLATFORM` | `local` | `local` deja el vídeo en `assets/output/`; `youtube` lo sube ([sección 8](#8-publicar-en-youtube)) |
| `VIDEO_TITLE_TEMPLATE` | `Historia: {title}` | Título de publicación. `{title}` es el único marcador permitido. En YouTube se limita a 100 caracteres y, si hay varias partes, termina en `(Parte 1/3)` |
| `TTS_VOICE` | `es-ES-AlvaroNeural` | Voz de `edge-tts`. Lista las disponibles con `.\.venv\Scripts\python.exe modules\tts.py --list-voices` |
| `TTS_RATE` | `+0%` | Velocidad, con signo y unidad (`+10%`, `-10%`) |
| `TTS_PITCH` | `+0Hz` | Tono, con signo y unidad (`+5Hz`, `-5Hz`) |
| `SINGLE_VIDEO_MAX_SECONDS` | `90` | Un vídeo que dure como mucho esto se sube entero |
| `PART_MIN_SECONDS` | `45` | Duración mínima de cada parte al dividir |
| `PART_MAX_SECONDS` | `90` | Duración máxima de cada parte al dividir |
| `SHOW_PART_LABEL` | `true` | Escribe "Parte X/Y" arriba de cada parte |
| `SHOW_PART_TITLE` | `true` | Pone el título de la historia encima de "Parte X/Y" (centrado, en hasta 3 líneas). Solo cuenta si `SHOW_PART_LABEL` es `true` |
| `RENDER_PRESET` | `veryfast` | Velocidad del codificador x264, de `ultrafast` a `veryslow`. Los más lentos comprimen algo mejor pero tardan mucho más |
| `RENDER_CRF` | `18` | Calidad del vídeo, entre 14 y 30. Más alto = archivo más pequeño y algo menos de calidad (21-23 suele bastar para el móvil) |
| `ARCHIVE_USED_FILES` | `true` | Si es `true` (por defecto), al terminar cada ciclo se mueven a `assets/usadas/` los audios, los maestros huérfanos y los temporales, en lugar de borrarlos. Tú decides cuándo vaciar esa carpeta desde la GUI. Los vídeos finales solo pasan a `usadas/` cuando los marcas como subidos. |
| `SCHEDULER_HOURS` | `8` | Horas entre ejecuciones del programador |
| `SCHEDULER_TIMEOUT_HOURS` | `3` | Tiempo máximo de una ejecución antes de detenerla |
| `NOTIFY_WEBHOOK_URL` | (vacío) | URL de un webhook (Discord, Slack...) para recibir los avisos |

Los tres valores de duración se miden en segundos y deben estar entre 20 y 180, con
`PART_MIN_SECONDS` menor o igual que `PART_MAX_SECONDS`. Si algo no es válido, la ejecución se
detiene con un mensaje claro.

La pestaña **Configuración** de la interfaz edita solo la voz, la velocidad, el tono, la plataforma y
la plantilla del título. El resto de variables se cambian a mano en el `.env`.

---

## 6. Ejecutar la aplicación

### Interfaz gráfica

```powershell
.\lanzar_gui.bat
```

La interfaz tiene cuatro pestañas:

- **Historias**: administra las historias pendientes y usadas. "Mover a pendientes" no sobrescribe
  una historia pendiente con el mismo nombre.
- **Configuración**: guarda la voz, la plataforma y la plantilla del título.
- **Ejecución**: inicia el pipeline, muestra los registros y la barra de progreso, y permite
  cancelarlo (se detiene también FFmpeg).
- **Archivos**: muestra cuánto ocupa `assets/usadas/`, permite abrir esa carpeta, vaciarla con
  confirmación y seleccionar varios vídeos finales para marcarlos como subidos. Al hacerlo, se mueven
  a `assets/usadas/videos/`. El resumen y la lista de vídeos se actualizan al terminar cada ciclo y
  después de mover archivos. La pestaña tiene desplazamiento vertical; la ventana abre en 900×650 y
  su tamaño mínimo es 800×550.

La interfaz **no** inicia el programador. Si ya hay un vídeo en proceso (desde otra ventana, la
terminal o el programador), muestra un aviso y no inicia un segundo; tendrás que esperar a que termine.

### Desde la terminal

```powershell
.\.venv\Scripts\python.exe run.py
```

Termina con código de salida `0` si todo fue bien, `1` si falló en cualquier fase y `3` si no se
inició porque ya hay otro vídeo en proceso.

### Programador automático

El programador lanza el pipeline cada `SCHEDULER_HOURS` horas. Hay **dos formas** de tenerlo en
marcha; elige una:

**Opción A: ventana abierta**

```powershell
.\.venv\Scripts\python.exe run_scheduler.py
```

Deja la ventana abierta; `Ctrl+C` lo detiene. Comprueba cada 30 segundos si toca ejecutar.

**Opción B: tarea de Windows (sin ventana, sobrevive a reinicios)**

```powershell
powershell -ExecutionPolicy Bypass -File .\instalar_tarea_programada.ps1
```

Crea la tarea `RedditVideoBot`, que ejecuta `run_scheduler.py --once` cada 30 minutos
(`-EveryMinutes 15` para cambiarlo). `--once` comprueba si toca, ejecuta si hace falta y sale. Solo
funciona con tu sesión de Windows iniciada. Para quitarla:
`powershell -ExecutionPolicy Bypass -File .\instalar_tarea_programada.ps1 -Remove`.

**Opciones de la línea de comandos** (`run_scheduler.py`): `--once`, `--now` (fuerza una ejecución
aunque no haya pasado el intervalo) y `--hours N`.

**Cómo se comporta:**

- Recuerda cuándo fue la última ejecución (`data/scheduler_state.json`): reiniciar el programador o
  el PC no genera un vídeo de más ni retrasa el siguiente.
- Si no hay historias pendientes, no lanza el pipeline: avisa **una sola vez** y espera a que añadas
  alguna. También avisa cuando procesa la última.
- Si una ejecución supera `SCHEDULER_TIMEOUT_HOURS`, la detiene con todos sus procesos (FFmpeg
  incluido).
- `data/scheduler.lock` evita que haya dos programadores a la vez. Además,
  `data/pipeline.lock` garantiza que solo haya un vídeo en proceso, venga de donde venga. Si la GUI
  o la terminal ya están trabajando, el programador espera a que terminen sin avisar ni contarlo como
  un fallo. Con la tarea de Windows, si un ciclo largo sigue en marcha, las comprobaciones siguientes
  lo detectan y no hacen nada.
- Su registro está en `logs/scheduler.log`; el del pipeline, en `logs/bot_AAAAMMDD.log`.

**Avisos:** cuando un ciclo falla, se agota el tiempo o se acaban las historias, se muestra una
notificación de Windows y, si has puesto `NOTIFY_WEBHOOK_URL`, se envía también a esa URL.

---

## 7. Cómo se trocean los vídeos

- Si el vídeo dura `SINGLE_VIDEO_MAX_SECONDS` (90 s) o menos, **se sube entero**.
- Si dura más, se divide en el **menor número de partes posible** de modo que ninguna pase de
  `PART_MAX_SECONDS`, repartiendo la duración de forma equilibrada. Cada parte dura entre
  `PART_MIN_SECONDS` y `PART_MAX_SECONDS`.
- Cada corte se coloca en el **final de una frase** cercano al reparto equilibrado, para no partir
  una frase por la mitad. Si no hay ninguno que respete los límites, se corta en el punto equilibrado.
- Cada parte lleva arriba el título de la historia y, debajo, "Parte X/Y" (`SHOW_PART_TITLE=false` deja
  solo "Parte X/Y"; `SHOW_PART_LABEL=false` quita todo). El título se escribe sin emojis, en hasta 3
  líneas de unos 28 caracteres, y se acorta con "…" si no cabe.

| Duración del vídeo | Resultado |
|---|---|
| 62 s, 89 s o 90 s | 1 vídeo entero |
| 91 s | 2 partes de ~45 s |
| 147 s | 2 partes de ~73 s |
| 181 s | 3 partes de ~60 s |

Los archivos salen en `assets/output/` como `<historia>.mp4` (entero) o `<historia>_part1.mp4`,
`<historia>_part2.mp4`... (por partes).

Para volver al estilo clásico de partes de menos de un minuto, usa
`SINGLE_VIDEO_MAX_SECONDS=60`, `PART_MIN_SECONDS=30` y `PART_MAX_SECONDS=55`. Cada plataforma tiene
sus propios límites de duración (YouTube Shorts admite hasta 3 minutos): compruébalos antes de
cambiar los valores.

---

## 8. Publicar en YouTube

1. Crea un proyecto en Google Cloud Console y habilita **YouTube Data API v3**.
2. Crea credenciales OAuth de tipo **aplicación de escritorio**.
3. Guarda el JSON de credenciales como `data/client_secrets.json`.
4. Pon `PUBLISH_PLATFORM=youtube` en el `.env` (o elige "youtube" en la pestaña Configuración).
5. Inicia una ejecución y completa la autorización de Google en el navegador (tienes 5 minutos; si
   no, esa subida se marca como fallida).

Qué esperar:

- La autorización se guarda en `data/youtube_token.json` y se renueva sola. Si Google la revoca o
  caduca (las apps en modo "pruebas" caducan a los 7 días), se vuelve a pedir.
- Los vídeos se suben como **no listados** (`unlisted`). Según la política de YouTube, los proyectos
  de API sin verificar pueden forzar que queden privados.
- Cada subida consume bastante cuota de la API: con la cuota por defecto salen unas **6 subidas al
  día**. Con ciclos cada 8 horas y varias partes por historia, puedes agotarla.
- Si un vídeo se divide, cada parte se sube con su título y el sufijo `(Parte 1/3)`. Todos los
  intentos, correctos o fallidos, quedan en `data/published_videos.json`.
- Si la subida falla, el vídeo sigue disponible en `assets/output/`.

**No compartas `client_secrets.json` ni `youtube_token.json`.**

---

## 9. Carpetas y archivos de estado

| Ruta | Contenido |
|---|---|
| `assets/audio/` | Narraciones MP3 generadas |
| `assets/gameplay/` | Vídeos de fondo disponibles |
| `assets/used_gameplays/` | Vídeos de fondo agotados |
| `assets/output/` | Vídeos finales |
| `assets/tmp/` | Temporales (etiquetas de las partes, vídeos de prueba); tras 1 día se mueven a `usadas/` |
| `assets/usadas/` | Archivos ya usados, hasta que vacíes la carpeta |
| `assets/usadas/videos/` | Vídeos finales que marcaste como subidos en la pestaña Archivos |
| `data/stories/` | Historias pendientes |
| `data/stories/usadas/` | Historias procesadas |
| `data/channels.txt` | Canales de YouTube de los que bajar gameplays |
| `data/video_progress.json` | Segundo hasta el que se ha usado cada gameplay |
| `data/story_history.json` | Historial de historias procesadas |
| `data/used_posts.json` | Registro informativo de historias usadas |
| `data/published_videos.json` | Resultado de cada intento de publicación |
| `data/downloaded_archive.txt` | IDs de vídeos ya descargados con `yt-dlp` |
| `data/run_status.json` | Estado de la última ejecución |
| `data/scheduler_state.json` | Última ejecución del programador y aviso de "sin historias" |
| `data/scheduler.lock` | Bloqueo entre programadores (se borra solo) |
| `data/pipeline.lock` | Bloqueo entre ejecuciones de vídeo; el sistema operativo lo libera al terminar el proceso |
| `logs/` | Un log por día del pipeline y `scheduler.log` |

Haz una copia de seguridad antes de editar a mano los archivos JSON. `video_progress.json` es el que
más conviene conservar: si lo borras, los gameplays empiezan de nuevo desde el segundo 0 y se
repetirían tramos.

**Archivo de usados.** Al terminar cada ciclo se mueven a `assets/usadas/` los audios, los
maestros huérfanos de más de 1 día y los temporales de `assets/tmp/` de más de 1 día. No se
borra nada automáticamente: tú decides cuándo vaciar `usadas/` desde la pestaña Archivos de la
GUI. Los vídeos finales de `assets/output/` solo pasan a `usadas/videos/` cuando los marcas
como subidos. Nunca se tocan las historias, `data/`, los gameplays ni `logs/`, y en el log
aparece cada archivo movido con el prefijo 📦. Los gameplays agotados de
`assets/used_gameplays/` y los logs no se mueven solos: revísalos de vez en cuando.

---

## 10. Solución de problemas

- **Falta FFmpeg**: instálalo, añádelo al `PATH` y reinicia PowerShell o la aplicación.
- **No hay historias pendientes**: añade archivos `.txt` a `data/stories/` o devuelve uno desde
  `usadas/` con el botón de la interfaz.
- **No hay gameplay**: coloca un vídeo compatible en `assets/gameplay/` o añade URL de canales a
  `data/channels.txt`. Los mensajes de `yt-dlp` aparecen en el log con el prefijo `[yt-dlp]`.
- **Configuración inválida**: el mensaje indica qué valor del `.env` corregir.
- **`faster-whisper no está instalado en este entorno`** (en el log): instálalo con el comando que
  muestra el propio aviso, que usa el Python correcto. El bot sigue funcionando con `openai-whisper`
  mientras tanto.
- **Error 403 al generar la voz**: actualiza `edge-tts`
  (`.\.venv\Scripts\python.exe -m pip install -U edge-tts`) y comprueba que la hora de Windows es
  correcta. A veces es un fallo puntual del servicio: el bot ya reintenta 3 veces.
- **Error `Requested format is not available` al descargar**: actualiza `yt-dlp`, instala Deno y
  comprueba los formatos con `.\.venv\Scripts\python.exe -m yt_dlp -F <URL del vídeo>`. Si solo
  salen imágenes (`storyboard`), es el problema del entorno JavaScript.
- **No se puede iniciar TTS o descargar**: comprueba la conexión a Internet y revisa el mensaje en la
  pestaña **Ejecución** y en `logs/`.
- **El montaje tarda mucho**: es normal sin GPU. En las mediciones del autor, un ciclo completo tarda
  entre 6 y 9 segundos por cada segundo de vídeo (unos 25 minutos para 170 s de vídeo y unos 52 para
  470 s con `RENDER_PRESET=veryfast`); casi todo es el render, no Whisper.
- **Whisper tarda o falla**: la primera ejecución descarga el modelo; comprueba la conexión y el
  espacio disponible.
- **`faster-whisper falló` en el log** (el bot sigue con `openai-whisper`, más lento): el log incluye el
  traceback completo justo debajo del aviso. Si el error es `open() got an unexpected keyword argument
  'metadata_errors'`, tienes una versión de PyAV (`av`) demasiado nueva; instala una compatible con
  `.\.venv\Scripts\python.exe -m pip install --only-binary=:all: "av<16"` (`requirements.txt` ya la fija).
- **No sale "Parte X/Y"**: si tu FFmpeg no incluye el filtro `drawtext`, el log lo avisa y las partes
  salen sin etiqueta. También puede estar desactivada con `SHOW_PART_LABEL=false`.
- **La subida a YouTube falla**: comprueba `PUBLISH_PLATFORM`, las credenciales OAuth, la
  autorización y `data/published_videos.json`.
- **El subtítulo se recorta**: ejecuta `.\.venv\Scripts\python.exe test_subtitles.py` y revisa las
  imágenes generadas en `test_output/`.
- **La historia se repite**: significa que no se pudo mover a `usadas/`; mira el último mensaje del
  log y cierra el archivo si lo tienes abierto.
- **El programador no hace nada**: mira `logs/scheduler.log`. Lo más habitual es que no queden
  historias pendientes (avisa una vez) o que aún no haya pasado el intervalo.
- **`Ya hay una ejecución del pipeline en curso`**: espera a que termine el otro vídeo. No borres
  `data/pipeline.lock`: el sistema operativo libera su bloqueo al acabar el proceso, incluso si se
  cancela o falla.
- **`Ya hay otro programador en marcha`**: hay otra ventana del programador o una tarea de Windows
  activa. Si crees que es un error y no hay nada ejecutándose, espera 5 minutos o borra
  `data/scheduler.lock`.
- **PowerShell no deja ejecutar `instalar_tarea_programada.ps1`**: usa el comando con
  `-ExecutionPolicy Bypass` de la [sección 6](#6-ejecutar-la-aplicación).

Los registros más recientes están en `logs/`. La interfaz muestra la salida de la ejecución actual;
`data/run_status.json` conserva el último estado.

Este programa se distribuye bajo la licencia MIT ([LICENSE](LICENSE)); las licencias del software de
terceros que usa están en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## 11. Licencia y comercialización

### Licencia actual del código: MIT

El código de esta aplicación se distribuye bajo la **licencia MIT**, que es permisiva: te permite usar,
modificar, vender y distribuir el programa sin tener que publicar tu propio código fuente.

### Qué tienes que tener en cuenta si quieres vender la app

- **Código tuyo:** bajo MIT, puedes venderlo como software cerrado (`.exe` sin código fuente).
- **PyAV (`av`) y FFmpeg:** el código de `av 15.1.0` es BSD-3-Clause, pero su wheel incluye libx264 y
  libx265, que son GPL. No la metas en un instalador cerrado sin resolverlo (`faster-whisper` depende de
  ella). FFmpeg es GPL/LGPL según la compilación, incluida la que trae `imageio-ffmpeg` y usa MoviePy.
- **edge-tts:** usa el servicio de voz de Microsoft. Si vendes la app, informa a tus clientes de que el
  audio se envía a los servidores de Microsoft para generar la voz.
- **YouTube API:** si activas `PUBLISH_PLATFORM=youtube`, estás sujeto a las condiciones de Google y a su
  política de datos.
- **Marcas:** antes de publicar bajo un nombre comercial, verifica que "Vertical Story Video Creator" no
  infrinja ninguna marca registrada.
- **Contrato:** considera añadir un EULA (términos de uso) y una política de privacidad para tus clientes.

### Resumen de licencias de terceros

La mayoría de las dependencias de Python son MIT, BSD, Apache 2.0 o Unlicense (uso comercial permitido).
El detalle completo está en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
