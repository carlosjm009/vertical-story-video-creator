# Guía de uso y funcionamiento

Esta guía describe el comportamiento implementado en el proyecto. Aunque el
nombre conserva la referencia a Reddit, la aplicación no descarga historias
de Reddit: procesa archivos de texto locales. La descarga automática se usa
para obtener vídeos de gameplay de los canales configurados.

## 1. Qué hace la aplicación

El programa convierte una historia local en uno o varios vídeos verticales:

1. Comprueba que FFmpeg está disponible y que la configuración es válida
   (plataforma de publicación, plantilla de título, formato de velocidad y tono).
2. Busca la primera historia `.txt` pendiente en `data/stories/`, por orden
   alfabético. Si no hay ninguna, se detiene sin descargar nada.
3. Comprueba si hay gameplays en `assets/gameplay/`. Si no hay, intenta descargar
   uno de los canales escritos en `data/channels.txt`.
4. Genera una narración en MP3 con `edge-tts` (con hasta 3 intentos si el
   servicio falla puntualmente).
5. Reserva el siguiente tramo no usado de un gameplay, usando
   `data/video_progress.json` como memoria.
6. Transcribe la narración con Whisper y genera subtítulos palabra por palabra.
7. Monta el vídeo en formato vertical 1080 × 1920 a 30 fps (el fondo se fija a
   30 fps desde el principio, aunque el gameplay original sea de 60; se cambia
   con `OUTPUT_FPS` en `modules/video_editor.py`, pero a 60 el render es mucho
   más lento). Si dura más de
   aproximadamente 60 segundos, se divide en partes de unos 55 segundos.
8. Publica: en modo `local` solo registra la ruta del archivo; en modo `youtube`
   sube cada parte (no listada).
9. Mueve la historia a `data/stories/usadas/` y la anota en el historial.

Los registros diarios se escriben en `logs/`. El estado de la última ejecución
se guarda en `data/run_status.json` (`running`, `completed`, `failed` o
`cancelled`).

### Cómo se decide qué historias están pendientes

La carpeta es la fuente de verdad:

- Un `.txt` en `data/stories/` está **pendiente** y se procesará.
- Un `.txt` en `data/stories/usadas/` ya se **procesó**.
- Para repetir una historia, devuelve su archivo a `data/stories/` o usa el
  botón **Mover a pendientes** de la GUI.
- Si al archivar ya existe un archivo con el mismo nombre en `usadas/`, no se
  sobrescribe: el nuevo se guarda con la fecha y hora añadidas al nombre.
- `data/used_posts.json` y `data/story_history.json` son solo registros.
  Borrarlos o editarlos **no** cambia qué historias se procesan.

### Si algo falla

- Si falla el audio, el fondo o el montaje, la historia **no** se mueve a
  `usadas/` y el tramo de gameplay **no** se consume: puedes volver a ejecutar.
- Si el vídeo se genera pero falla la **publicación**, el vídeo queda en
  `assets/output/`, la historia se da por usada (para no gastar otro tramo de
  gameplay regenerándola) y la ejecución se marca como fallida. El motivo queda
  en el log y en `data/published_videos.json`.
- Un fallo al mover la historia a `usadas/` (por ejemplo, si la tienes abierta en
  otro programa) también se marca como fallido: ciérrala o se repetirá.

## 2. Requisitos

- Windows y Python 3.10 o posterior (con Tkinter, que viene con el instalador
  oficial).
- FFmpeg instalado y disponible en `PATH`. ImageMagick **ya no** es necesario.
- Para descargar gameplays de YouTube, yt-dlp necesita un entorno JavaScript:
  instala **Deno** (deno.com) y reinicia la consola. Sin él, YouTube puede
  ocultar formatos de vídeo y la descarga falla.
- Mantén `yt-dlp` y `edge-tts` actualizados
  (`.\.venv\Scripts\python.exe -m pip install -U yt-dlp edge-tts`): YouTube y
  Microsoft cambian sus servicios con frecuencia y las versiones antiguas dejan
  de funcionar.
- Conexión a Internet para `edge-tts`, las descargas de YouTube y la descarga
  inicial del modelo de Whisper.
- Espacio libre para los audios, los vídeos descargados y el render final.

Whisper usa el modelo `base` y PyTorch. El procesamiento puede tardar bastante
en una máquina sin GPU; una GPU compatible puede acelerarlo.

## 3. Instalación en Windows

Abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Si PowerShell no permite activar el entorno virtual, puedes omitir la
activación y anteponer `.\.venv\Scripts\python.exe` a los comandos Python.
El lanzador `lanzar_gui.bat` también usa ese entorno virtual.

Instala FFmpeg por separado y cierra y vuelve a abrir la consola después de
añadir su carpeta a `PATH`.

## 4. Preparar las entradas

### Historias

Coloca un archivo `.txt` por historia dentro de `data/stories/`. El formato
recomendado es:

```text
Título de la historia

Texto completo de la historia. Puede ocupar varios párrafos.
```

La primera línea se toma como título; una línea en blanco separa el título del
cuerpo. Si no hay cuerpo aparte, todo el archivo se interpreta como cuerpo y el
título se genera a partir del nombre del archivo. Se recomienda guardar en
UTF-8; si un archivo está en Windows-1252 se lee igualmente, con un aviso.

El **nombre del archivo decide el orden** (alfabético, sin distinguir
mayúsculas). Para una historia en varias partes, usa nombres como
`historia parte 1.txt`, `historia parte 2.txt`.

También puedes crear, editar, borrar, restaurar y consultar historias desde la
pestaña **Historias** de la interfaz. Al guardar una historia nueva, la
aplicación crea un nombre de archivo a partir del título. Al **editar** una
historia existente su nombre no cambia, para no alterar el orden.

### Vídeos de fondo

Puedes copiar vídeos `.mp4`, `.mov`, `.avi` o `.webm` a `assets/gameplay/`.
Cuando esa carpeta está vacía, `modules/downloader.py` lee las direcciones de
canal de YouTube de `data/channels.txt` y usa `yt-dlp` para descargar un vídeo
nuevo (hasta 1080 p de lado menor). El archivo `data/downloaded_archive.txt`
evita descargar de nuevo los mismos vídeos. Los fragmentos sueltos que deja
yt-dlp si se interrumpe una descarga (`ID.f137.mp4`) se ignoran.

Para elegir el tramo, se usa el primer gameplay (por nombre) al que le quede
metraje suficiente para toda la narración. Si ninguno lo tiene, se usa el que
más conserve y el fondo se repite en bucle el resto de la narración. Los
gameplays agotados se mueven a `assets/used_gameplays/`, y si no queda ninguno
se intenta descargar otro automáticamente.

Usa únicamente vídeos que tengas derecho a utilizar.

## 5. Configuración

El archivo `.env` controla estas opciones:

```dotenv
PUBLISH_PLATFORM=local
VIDEO_TITLE_TEMPLATE=Historia: {title}
TTS_VOICE=es-ES-AlvaroNeural
TTS_RATE=+0%
TTS_PITCH=+0Hz
```

- `PUBLISH_PLATFORM`: `local` (no sube nada; deja el vídeo en `assets/output/`)
  o `youtube` (lo sube con la API oficial).
- `VIDEO_TITLE_TEMPLATE`: título de publicación; `{title}` se sustituye por el
  título de la historia. Es la única llave permitida. En YouTube el título se
  limita a 100 caracteres y, si hay varias partes, termina en `(Parte 1/3)`.
- `TTS_VOICE`: voz de `edge-tts`. Lista las disponibles con
  `.\.venv\Scripts\python.exe modules\tts.py --list-voices`.
- `TTS_RATE` y `TTS_PITCH`: velocidad y tono, con signo y unidad
  (`+10%`, `-5Hz`). Si el formato no es válido, la ejecución se detiene con un
  mensaje claro.

La pestaña **Configuración** guarda estos valores en `.env`. Los cambios se
aplican en la **siguiente** ejecución (no afectan a una que esté en curso).

### Activar YouTube

1. Crea un proyecto en Google Cloud Console y habilita YouTube Data API v3.
2. Crea credenciales OAuth de tipo aplicación de escritorio.
3. Guarda el JSON de credenciales como `data/client_secrets.json`.
4. Selecciona `youtube` en la configuración.
5. Inicia una ejecución y completa la autorización de Google en el navegador
   (hay 5 minutos para hacerlo).

La autorización se conserva en `data/youtube_token.json` y se renueva sola; si
Google la revoca o caduca, se vuelve a pedir. Los vídeos se publican como **no
listados** (`unlisted`). Según la política de YouTube, los proyectos de API sin
verificar pueden forzar que los vídeos queden privados. La subida consume
bastante cuota diaria de la API (unas 6 subidas al día con la cuota por
defecto). Los resultados de cada intento se guardan en
`data/published_videos.json`. No compartas las credenciales OAuth ni el token.

## 6. Ejecutar la aplicación

### Interfaz gráfica

```powershell
.\lanzar_gui.bat
```

La interfaz tiene cuatro pestañas:

- **Historias**: administra las historias pendientes y usadas. "Mover a
  pendientes" no sobrescribe una historia pendiente con el mismo nombre.
- **Configuración**: guarda la plataforma, la plantilla del título y las
  opciones de voz.
- **Ejecución**: inicia el pipeline, muestra los registros y la barra de
  progreso, y permite cancelarlo (se detiene también FFmpeg).
- **Archivos**: abre las carpetas principales del proyecto.

### Ejecución desde la terminal

```powershell
.\.venv\Scripts\python.exe run.py
```

Termina con código de salida `0` si todo fue bien y `1` si falló en cualquier
fase. También puedes ejecutar `.\.venv\Scripts\python.exe main.py` directamente.

### Ejecución programada

```powershell
.\.venv\Scripts\python.exe run_scheduler.py
```

El programador ejecuta un ciclo inmediatamente y después cada ocho horas
(`HOURS_INTERVAL` en el propio archivo). Mantén abierta la ventana mientras
quieras que siga activo; `Ctrl+C` lo detiene. Si un ciclo falla, lo indica y
sigue con el siguiente. La interfaz gráfica no inicia este programador.

## 7. Qué hace cada archivo de código

### Entradas y configuración

- `config.py`: define rutas, crea las carpetas necesarias, lee el `.env`,
  valida la configuración y guarda cambios en él.
- `main.py`: coordina el pipeline completo, crea los registros, comprueba
  FFmpeg y archiva historias y tramos de gameplay al terminar.
- `run.py`: entrada corta para ejecutar el pipeline.
- `run_scheduler.py`: ejecuta el pipeline inmediatamente y lo repite cada ocho horas.
- `gui.py`: interfaz Tkinter; ejecuta `main.py` en segundo plano y muestra su salida.
- `lanzar_gui.bat`: inicia la interfaz usando el Python del entorno `.venv`.

### Módulos

- `modules/story_loader.py`: lee y separa título y cuerpo de las historias y
  archiva los archivos terminados.
- `modules/downloader.py`: comprueba los gameplays y, cuando no hay ninguno,
  busca un vídeo nuevo en los canales configurados con `yt-dlp`.
- `modules/tts.py`: convierte el texto en audio con `edge-tts`.
- `modules/video_editor.py`: selecciona el tramo de fondo, conserva el progreso,
  transcribe el audio con Whisper, crea los subtítulos, renderiza y divide
  vídeos largos.
- `modules/publisher.py`: conserva los resultados de publicación local o los
  sube a YouTube mediante OAuth.

### Prueba auxiliar

- `test_subtitles.py`: crea imágenes de palabras de prueba para comprobar que
  los subtítulos no se recortan, sin ejecutar el pipeline. Ejecútalo con
  `.\.venv\Scripts\python.exe test_subtitles.py`; genera imágenes en `test_output/`.

## 8. Carpetas y archivos de estado

- `assets/audio/`: narraciones MP3 generadas.
- `assets/gameplay/`: vídeos de fondo disponibles.
- `assets/used_gameplays/`: vídeos de fondo agotados.
- `assets/output/`: vídeos finales. Un vídeo corto se guarda como `<historia>.mp4`;
  uno largo, como `<historia>_part1.mp4`, `<historia>_part2.mp4`...
- `data/stories/`: historias pendientes.
- `data/stories/usadas/`: historias procesadas.
- `data/story_history.json`: historial de historias procesadas.
- `data/used_posts.json`: registro informativo de historias usadas.
- `data/video_progress.json`: segundo hasta el que se ha usado cada gameplay.
- `data/downloaded_archive.txt`: IDs de vídeos descargados con `yt-dlp`.
- `data/run_status.json`: estado de la última ejecución.
- `data/published_videos.json`: historial de intentos de publicación.
- `logs/`: registros diarios del pipeline.

Haz una copia de seguridad antes de editar a mano los archivos JSON.
`video_progress.json` es el que más conviene conservar: si lo borras, los
gameplays empiezan de nuevo desde el segundo 0 y se repetirían tramos.

## 9. Solución de problemas

- **Falta FFmpeg**: instálalo, añádelo a `PATH` y reinicia PowerShell o la aplicación.
- **No hay historias pendientes**: añade archivos `.txt` a `data/stories/` o
  devuelve uno desde `usadas/` con el botón de la GUI.
- **No hay gameplay**: coloca un vídeo compatible en `assets/gameplay/` o añade
  URLs de canales a `data/channels.txt`. Los mensajes de yt-dlp aparecen en el
  log con el prefijo `[yt-dlp]`.
- **Configuración inválida**: el mensaje indica qué valor del `.env` corregir.
- **No se puede iniciar TTS o descargar**: comprueba la conexión a Internet y
  revisa el mensaje en la pestaña **Ejecución** y en `logs/`.
- **Error `Requested format is not available` al descargar**: actualiza yt-dlp,
  instala Deno y comprueba los formatos con
  `.\.venv\Scripts\python.exe -m yt_dlp -F <URL del vídeo>`. Si solo salen
  imágenes (`storyboard`), es el problema del entorno JavaScript.
- **Error 403 al generar la voz**: actualiza `edge-tts` (ver Requisitos) y
  comprueba que la hora de Windows es correcta.
- **El montaje tarda mucho**: es normal sin GPU. Whisper apenas influye; el
  tiempo se va en codificar el vídeo en CPU. Como referencia, un vídeo de unos
  2,5 minutos tardó unos 18 minutos en un PC sin GPU.
- **Whisper tarda o falla**: la primera ejecución puede descargar el modelo;
  comprueba la conexión, el espacio disponible y que PyTorch esté instalado.
- **La subida a YouTube falla**: comprueba `PUBLISH_PLATFORM`, las credenciales
  OAuth, la autorización y `data/published_videos.json`.
- **El subtítulo se recorta**: ejecuta `test_subtitles.py` y revisa las imágenes
  generadas antes de volver a ejecutar todo el pipeline.
- **La historia se repite**: significa que no se pudo mover a `usadas/`; mira el
  último mensaje del log y cierra el archivo si lo tienes abierto.

Los registros más recientes están en `logs/`. La GUI muestra la salida de la
ejecución actual; `data/run_status.json` conserva el último estado.
