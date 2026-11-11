# Hoja de ruta — Reddit Story Video Bot

> Documento vivo. Marca `[x]` cuando algo esté hecho. Las estimaciones de tiempo son
> orientativas, no compromisos. Última revisión: 2026-11-11.

Índice: [1. Estado actual](#1-estado-actual) · [2. Haz esto ya](#2-haz-esto-ya) ·
[3. Pasos priorizados](#3-pasos-priorizados) · [4. Ideas pendientes](#4-ideas-pendientes-backlog) ·
[5. Plan para el .exe](#5-plan-para-convertirlo-en-exe) · [6. Documentación](#6-documentación-readme-vs-guía) ·
[7. Decisiones abiertas](#7-decisiones-abiertas)

---

## 1. Estado actual

### Hecho (8–11 de noviembre de 2026)

- [x] **Título mal calculado.** Si la primera línea del `.txt` tiene más de 150 caracteres, o no hay
  cuerpo aparte, el título se genera a partir del nombre del archivo y **no se narra**
  (`modules/text_utils.py`, usado por `story_loader.py`, `tts.py` y `main.py`).
- [x] **Emojis.** Se quitan del título y del cuerpo antes de generar la voz.
- [x] **Troceado por frases.** Los cortes caen en el final de frase más tardío que quepa en
  `PART_MAX_SECONDS` (55 por defecto), nunca dejan una parte final de menos de 10 s y cada parte
  lleva "Parte X/Y" arriba (`modules/splitting.py`, `video_editor.py`).
- [x] **Programador.** Recuerda la última ejecución (`data/scheduler_state.json`), no lanza nada si no
  hay historias, avisa una sola vez, mata ejecuciones de más de 3 h, tiene `--once`/`--now`/`--hours`,
  escribe en `logs/scheduler.log` y usa un bloqueo para no duplicarse. Hay también
  `instalar_tarea_programada.ps1` y avisos por notificación de Windows y webhook opcional.
- [x] **Punto 7.** `faster-whisper` como transcriptor preferido (con respaldo a `openai-whisper`),
  `requirements.txt` con rangos, `requirements.lock.txt` con versiones exactas y 23 tests en `tests/`.

### Comprobado en un ciclo real (11/11, 09:57–10:16)

- El pipeline completo funcionó con los cambios: historia → voz → subtítulos → troceado →
  publicación local → historia movida a `usadas/`.
- El troceado nuevo hizo lo esperado: un vídeo de 66,2 s salió en 2 partes con el corte en **54,1 s**
  (final de frase), no en los 55,0 s exactos de antes.
- El programador avisó al terminar la última historia pendiente y fijó la próxima ejecución a las 17:57.
- `compileall` sin errores y los 23 tests en verde.

### Problemas y dudas detectados

1. **`faster-whisper` está instalado en el Python global, no en el `.venv`.** El `pip install` se ejecutó
   sin activar el entorno virtual (en el log se ve `...\AppData\Local\Python\pythoncore-3.14-64`). Por
   eso el bot sigue usando `openai-whisper` y muestra el aviso de FP16. Solución en la sección 2.
2. **Ahora mismo no hay nada programado.** El `--once` lo lanzaste a mano: el "próxima ejecución 17:57"
   solo se cumple si hay un programador en marcha (bucle en una ventana o tarea de Windows).
3. **No hay historias pendientes** (`data/stories/` solo tiene el README). A las 17:57, aunque toque,
   el programador no lanzará nada.
4. **La etiqueta "Parte X/Y" no está comprobada a simple vista.** No hay aviso de `drawtext` en el log
   (si fallara, se registraría y la parte saldría sin etiqueta), así que probablemente se escribió, pero
   conviene abrir un vídeo y verlo.
5. **Este ciclo fue más lento que el del 8 de noviembre.**

   | Fase | 8/11 (68,5 s de vídeo) | 11/11 (66,2 s de vídeo) |
   |---|---|---|
   | Render del vídeo maestro | 10 min 23 s | 13 min 49 s |
   | Troceado | 1 min 54 s | 3 min 50 s |
   | Ciclo completo | 13 min 06 s | 18 min 34 s |

   Puede ser carga puntual del PC (instalabas paquetes) o el filtro de la etiqueta, que obliga a
   recodificar con un filtro de vídeo. No es concluyente: hay que medir más ciclos.
6. **Los vídeos pesan mucho.** Una historia de 66 s ocupa unos 109 MB y las de 147 s unos 200 MB. A tres
   ciclos al día son unos 0,3–0,6 GB diarios (10–18 GB al mes) más los audios, y nada se borra.

---

## 2. Haz esto ya

Son unos 15 minutos y no requieren cambios de código.

1. **Instalar `faster-whisper` en el entorno correcto.**

   ```powershell
   cd /d D:\carlos\programar\reddit_video_bot
   .\.venv\Scripts\python.exe -m pip install faster-whisper
   ```

   En el siguiente ciclo, el log debe mostrar `Transcribiendo con faster-whisper` **sin** la línea
   siguiente de `openai-whisper` ni el aviso de FP16. La primera vez descargará el modelo `base`
   (unos 140 MB). Cuando funcione, regenera el archivo de versiones:
   `.\.venv\Scripts\python.exe -m pip freeze > requirements.lock.txt`.
2. **Ver un vídeo de `assets/output/`** y comprobar que "Parte 1/2" aparece arriba, que no tapa los
   subtítulos del centro y que el corte cae al final de una frase.
3. **Hacer commit** de los cambios (`git status`, `git add -A`, `git commit`). `.gitignore` ya excluye
   `.env`, `data/` y `assets/`.
4. **Elegir cómo se ejecutará el programador** (solo una de las dos):
   - Ventana abierta: `.\.venv\Scripts\python.exe run_scheduler.py`.
   - Tarea de Windows sin ventana: `.\instalar_tarea_programada.ps1` (para quitarla, con `-Remove`).
5. **Añadir historias** a `data/stories/` (o desde la pestaña Historias de la GUI).

---

## 3. Pasos priorizados

Cada punto indica por qué importa, cómo abordarlo, cuánto cuesta y cuándo se da por hecho.

### P1. Reorganizar la documentación

- **Por qué:** `README.md`, `GUIA_DE_USO.md`, `data/README.md` y `data/stories/README.md` se solapan y ya
  se contradicen. Además `.gitignore` ignora `data/`, así que los dos README de esa carpeta nunca se
  versionan. Detalle en la [sección 6](#6-documentación-readme-vs-guía).
- **Cómo:** opción A de la sección 6 (README corto + guía como manual único + `docs/DESARROLLO.md`).
- **Esfuerzo:** 1–2 horas. Sin riesgo para el código.
- **Hecho cuando:** cada dato aparece en un solo sitio y la guía ya no contiene afirmaciones falsas.

### P2. Candado a nivel de pipeline

- **Por qué:** hoy el bloqueo solo protege al programador contra otro programador. Si pulsas "Generar
  vídeo" en la GUI, o lanzas `run.py`, mientras el programador está ejecutando, dos procesos podrían
  procesar la misma historia y el mismo tramo de gameplay.
- **Cómo:** mover el bloqueo a `main.py` (`data/pipeline.lock`) para que GUI, `run.py` y programador lo
  respeten. Conviene un bloqueo del sistema operativo (`msvcrt.locking` en Windows, o la librería
  `portalocker`) en lugar del criterio actual de "archivo modificado hace menos de 5 minutos": lo libera
  Windows solo cuando el proceso muere, también al cancelar desde la GUI, y no existen bloqueos
  "huérfanos". Si el pipeline está ocupado, la GUI debe mostrar un mensaje claro.
- **Esfuerzo:** 1–2 horas más una prueba con la GUI y el programador a la vez.
- **Hecho cuando:** lanzar una segunda ejecución mientras hay una en curso se rechaza con un mensaje
  claro, y tras matar el proceso se puede volver a lanzar sin borrar nada a mano.

### P3. Acelerar el render

El render de MoviePy compone cada fotograma 1080×1920 con cientos de clips de texto. Eso, y no Whisper,
es lo que tarda: unos 10–14 minutos para algo más de un minuto de vídeo.

- **P3a. Ganancia rápida (5 minutos):** pasar el preset de x264 de `medium` a `veryfast` en el render
  maestro (`preset="veryfast"` en `write_videofile`) y en el comando de troceado. Mantiene el CRF, así
  que la calidad visual es parecida y el archivo pesa algo más. Mide antes y después con el mismo vídeo.
- **P3b. Tamaño de archivo:** subir el CRF de 18 a 21–23 reduce bastante el peso. Las plataformas
  recomprimen de todos modos; prueba con una historia y mira el resultado en el móvil.
- **P3c. Pipeline directo con ffmpeg (1–2 días):**
  1. Transcribir primero (ya se hace) y calcular los tramos con `compute_split_ranges`.
  2. Generar un archivo de subtítulos `.ass`, un evento por palabra, con el mismo estilo (Impact 110,
     amarillo, contorno negro). Para cada parte, con los tiempos desplazados.
  3. Una llamada a ffmpeg **por parte** con: gameplay (`-ss`/`-t`), audio de la parte y un filtro
     `crop → scale 1080x1920 → fps 30 → ass → drawtext("Parte X/Y")`, bucle del gameplay si falta
     metraje.
  4. Se eliminan el vídeo maestro y la segunda recodificación, y con ellos MoviePy y Pillow, el hack de
     la altura de la caja de subtítulos y `test_subtitles.py`. También se reduce el tamaño del .exe.
  5. Las duraciones se leen con `ffprobe`.
  - **Aceleración por hardware:** según tu README no tienes GPU dedicada. Comprueba tus codificadores con
    `ffmpeg -encoders | findstr h264`: `h264_nvenc` (NVIDIA), `h264_qsv` (Intel) o `h264_amf` (AMD). Con
    CPU, la ganancia sale sobre todo de quitar MoviePy y de `veryfast`.
  - **Tiempo esperado:** probablemente de varios minutos en vez de más de diez. Es una estimación: hay
    que medirlo.
  - **Riesgo:** la fidelidad visual de los subtítulos (posición y contorno) debe compararse con la
    versión actual. Conviene conservar el camino antiguo tras un ajuste (`RENDER_ENGINE=moviepy|ffmpeg`)
    hasta fiarse del nuevo.
- **Hecho cuando:** un vídeo de ~1 minuto tarda claramente menos de lo actual y los subtítulos se ven
  igual.

### P4. Decidir la duración de las partes

- **Por qué:** YouTube Shorts admite hasta **3 minutos** desde octubre de 2024 (y debe ser vertical o
  cuadrado). Una historia de 2:30 podría ser un solo vídeo, con menos subidas y sin cortes.
- **Cómo:** probar `PART_MAX_SECONDS=180` en YouTube. Fíjate en la retención, no solo en las
  visualizaciones. TikTok tiene sus propios límites: compruébalos antes de fijar un valor único. El
  troceado por frases ya funciona con cualquier valor entre 20 y 180.
- **Esfuerzo:** cambiar un valor del `.env`. Es una decisión de contenido.

### P5. YouTube: cuota y privacidad

- **Cuota:** la cuota por defecto permite unas **6 subidas al día**. Con ciclos cada 8 horas (3 al día) y
  2–3 partes cada uno hay 6–9 subidas: se agotaría. Opciones: partes más largas (P4), ciclos cada 12
  horas, o solicitar más cuota a Google.
- **Privacidad:** `privacyStatus` está fijo en `unlisted` en `modules/publisher.py`. Conviene
  `YOUTUBE_PRIVACY=unlisted|private|public` en el `.env`, y también la descripción y las etiquetas
  configurables.
- **Verificación de la API:** los proyectos sin verificar pueden forzar que los vídeos queden privados.
  Documentado en la guía; hay que tenerlo en cuenta antes de planificar publicaciones públicas.
- **Esfuerzo:** 1–2 horas para lo configurable. La cuota es un trámite con Google.

### P6. Limpieza automática de archivos

- **Por qué:** `assets/audio/`, `assets/output/` y los masters huérfanos crecen sin parar (ver el
  problema 6 de la sección 1). Un `_master.mp4` a medias se queda si se cancela un render.
- **Cómo:** `modules/cleanup.py` que, al terminar cada ciclo, borra audios de más de N días, masters
  huérfanos y, opcionalmente, vídeos ya publicados con éxito de más de N días. `CLEANUP_DAYS=14` en el
  `.env`; `0` desactiva la limpieza. Registrar lo borrado y nunca tocar historias ni `data/`.
- **Hecho cuando:** tras varios ciclos, `assets/` deja de crecer indefinidamente.

### P7. Pequeños arreglos y tests

- [ ] Registrar **por qué** falta `faster-whisper` (hoy el `ImportError` se descarta sin decir nada).
- [ ] En `--once`, bajar a nivel informativo el aviso de "ya hay otro programador" y salir con código 0:
  con la tarea de Windows cada 30 minutos, genera una línea de error cada media hora mientras hay un
  ciclo en marcha.
- [ ] Tests para `story_loader` (título largo, archivo vacío, codificación), para `_is_due` y
  `check_and_run` del programador (con el pipeline simulado) y para `config.validate_backend_settings`.
- [ ] Guardar `instalar_tarea_programada.ps1` con BOM UTF-8 para que Windows PowerShell 5.1 muestre bien
  las tildes.
- [ ] Revisar `GUIA_DE_USO.md` (ver P1).

---

## 4. Ideas pendientes (backlog)

Ordenadas dentro de cada área por valor aproximado.

**Contenido**
- Importar historias desde la GUI (pegar texto o URL) y guardarlas con el formato correcto.
- Traducción automática de historias en otro idioma, con revisión antes de narrar.
- Generación de título, descripción y hashtags para cada publicación.

**Organización de historias**
- **Una carpeta por historia** (pedido el 11/11/2026). Hoy todos los `.txt` están sueltos en
  `data/stories/`, se procesan por orden alfabético y las historias en varias partes solo se distinguen
  por el nombre (`... parte 1.txt`, `... parte 2.txt`).
  - **Propuesta:** `data/stories/<título>/historia.txt`. Las historias en varias partes irían como
    `parte 1.txt`, `parte 2.txt` dentro de su carpeta. Al terminar, se mueve la carpeta entera a
    `data/stories/usadas/<título>/`, y los resultados (audio y vídeos) a `assets/output/<título>/`.
  - **A decidir:** cómo se nombran las carpetas (hay que quitar los caracteres que Windows no admite:
    `? : " < > | * / \`) y cómo se ordenan (¿prefijo numérico?). Con títulos largos, además, hay que vigilar
    el límite de 260 caracteres de ruta de Windows.
  - **Compatibilidad:** seguir aceptando `.txt` sueltos durante la transición (`get_next_story` buscaría
    primero en las carpetas y después `*.txt`), con un botón o script que migre los existentes.
  - **Toca:** `story_loader.py` (`get_next_story`, `mark_story_as_used`), `main.py` (rutas de salida), la
    pestaña Historias de la GUI, `GUIA_DE_USO.md` y `docs/DESARROLLO.md` (sección de historias), y nuevos
    tests de `story_loader`. Conviene hacerlo junto con P1 y P7, que ya tocan esos documentos y tests.
  - **Hecho cuando:** cada historia vive en su carpeta, una ejecución completa la mueve a `usadas/` con sus
    vídeos agrupados, y los `.txt` sueltos antiguos siguen funcionando.

**Vídeo**
- Tarjeta de título estilo Reddit al principio del vídeo.
- Música de fondo a volumen bajo (con licencia libre).
- Estilos de subtítulo configurables (color, tamaño, posición) desde la GUI.
- Aviso final "Parte 2 en el siguiente vídeo" y varios gameplays alternados.

**Voz**
- `edge-tts` usa un servicio no oficial de Microsoft y ya falló con un 403. Un motor de respaldo local
  (por ejemplo Piper) evitaría que el programador falle por una caída externa.

**Publicación**
- Hoy solo YouTube. TikTok e Instagram exigen aprobación para publicar por API; lo realista es dejar los
  vídeos organizados por historia y parte para subirlos a mano, y registrar qué se subió.

**Mantenimiento y repositorio**
- Mover los dos PDF de la raíz a `docs/` (o fuera del repositorio) y revisar que no contengan datos
  privados.
- Ajustar `.gitignore`: quitar `data/` completo y listar solo lo que de verdad no debe subirse
  (`data/*.json`, `data/youtube_token.json`, `data/client_secrets.json`, `data/stories/`).
- Control de versiones del propio bot (número de versión y registro de cambios).

**Riesgo de contenido**
- Historias de otros y gameplay ajeno pueden chocar con las políticas de contenido reutilizado y de
  monetización de las plataformas. No es un problema técnico, pero condiciona la estrategia.

---

## 5. Plan para convertirlo en .exe

Es viable, pero **no basta con ejecutar PyInstaller**: el código actual asume que existe Python, el
código fuente y una carpeta de proyecto escribible.

### Obstáculos del código actual

| # | Obstáculo | Por qué rompe | Solución |
|---|---|---|---|
| 1 | Rutas | `config.py` usa `Path(__file__).parent`; en un .exe eso apunta a una carpeta interna/temporal | Separar `RESOURCE_DIR` (solo lectura, dentro del paquete) de `APP_DIR` (datos del usuario: `.env`, `data/`, `assets/`, `logs/`) |
| 2 | Subprocesos | La GUI y el programador lanzan `python main.py`; en un .exe no hay Python ni `main.py` | Una entrada única con subcomandos: `RedditVideoBot.exe` (GUI), `--pipeline`, `--scheduler`, y un `launcher.py` que construya el comando (`sys.executable` si está empaquetado) |
| 3 | FFmpeg | `main.py` comprueba `ffmpeg` en el `PATH` | Incluir `ffmpeg.exe` junto al programa y resolverlo desde `config` |
| 4 | PyTorch | `openai-whisper` arrastra varios GB | Usar solo `faster-whisper` (usa PyAV para leer audio, así que tampoco necesita ffmpeg para transcribir) |
| 5 | Modelo de Whisper | Se descarga en la primera ejecución a la caché del usuario | Incluir el modelo en el paquete o descargarlo a `APP_DIR` al primer arranque |
| 6 | Descarga de gameplays | `yt-dlp` necesita Deno (cientos de MB) | Hacerla opcional: el usuario añade sus vídeos, o la función avisa si falta Deno |
| 7 | Fuente | Se usa `C:\Windows\Fonts\Impact.ttf` | Impact no se puede redistribuir: incluir una fuente libre (por ejemplo Anton, licencia OFL) |
| 8 | Consola | Un .exe sin ventana no tiene `stdout` | El programador ya lo tolera; para la GUI, que lea el log del archivo o que el proceso del pipeline sea un ejecutable con consola oculta. **A validar en pruebas** |
| 9 | Actualizaciones | `edge-tts` y `yt-dlp` se rompen cada pocos meses y no se puede hacer `pip install -U` | Publicar versiones nuevas con frecuencia, o dejar `yt-dlp` como `.exe` externo que se actualiza solo |

### Fases

**Fase 0 — Decidir el alcance.** ¿Es solo para ti o para repartir? Si es solo para ti, un acceso directo
a `pythonw.exe` con icono (o la tarea programada actual) da casi el mismo resultado con una décima parte
del esfuerzo. El resto del plan asume que se reparte.

**Fase A — Preparar el código** (útil aunque nunca hagas el .exe; 2–4 días):
- [ ] A1. `APP_DIR` y `RESOURCE_DIR` en `config.py`, detectando si el programa está empaquetado.
- [ ] A2. `app.py` con subcomandos y `launcher.py`; adaptar la GUI, el programador y el script de la
  tarea programada.
- [ ] A3. Ruta de ffmpeg configurable y comprobación de requisitos en un solo sitio.
- [ ] A4. Quitar `openai-whisper`/PyTorch (y MoviePy si se hace P3c).
- [ ] A5. Fuente libre incluida en el paquete.
- [ ] A6. Modelo de Whisper en `APP_DIR`, con descarga al primer arranque y mensaje claro.
- [ ] A7. Menú Ayuda que abre la guía, que se distribuirá con la aplicación.

**Fase B — Construir** (1–2 días):
- [ ] B1. PyInstaller en modo **carpeta** (`onedir`), no un único `.exe`: arranca más rápido y da menos
  falsos positivos de antivirus. GUI sin consola, más un ejecutable de consola para el pipeline.
- [ ] B2. `build_exe.ps1` y un `.spec` con los datos de los paquetes que lo necesiten (por ejemplo los
  documentos de descubrimiento de `googleapiclient`).
- [ ] B3. Probar en un Windows limpio (máquina virtual o PC sin Python): GUI, un ciclo completo,
  cancelación, programador, subida a YouTube y descarga de gameplay.

**Fase C — Instalador** (1 día):
- [ ] C1. Instalador con Inno Setup: accesos directos, carpeta de datos en `%APPDATA%` o junto al programa,
  y desinstalación que **no** borre historias ni credenciales.
- [ ] C2. La tarea programada apunta al `.exe` (`--scheduler --once`).

**Fase D — Mantenimiento** (continuo):
- [ ] D1. Versionado y registro de cambios.
- [ ] D2. Proceso de actualización para `edge-tts` y `yt-dlp` (o CI que reconstruya el instalador).
- [ ] D3. Firma de código, de pago, si lo repartes: reduce los avisos de SmartScreen y antivirus.

### Tamaño y licencias
- **Tamaño:** del orden de cientos de MB con `faster-whisper` y ffmpeg incluidos, y varios GB con
  PyTorch. Orden de magnitud: hay que medirlo.
- **FFmpeg:** las compilaciones con x264 son GPL. Al redistribuirlas hay que cumplir la licencia
  (aviso y acceso al código fuente).

---

## 6. Documentación: README vs guía

### Situación

Cuatro documentos hablan de lo mismo y se contradicen:

| Tema | `README.md` | `GUIA_DE_USO.md` | `data/README.md` | `data/stories/README.md` |
|---|---|---|---|---|
| Qué hace el programa | sí | sí | | |
| Instalación | sí | sí | | |
| Formato de historias | sí | sí | | sí |
| Configuración | parcial | sí | | |
| Subida a YouTube | parcial | sí | sí | |
| Estructura de archivos | sí | sí | | |
| Problemas | | sí | | |

### Lo que hoy es falso en `GUIA_DE_USO.md`

- El troceado en partes fijas de ~55 s (ahora corta por frases y respeta `PART_MAX_SECONDS`).
- `HOURS_INTERVAL` "en el propio archivo": ahora es `SCHEDULER_HOURS` en el `.env`.
- El programador "ejecuta un ciclo inmediatamente": ahora respeta la última ejecución.
- Whisper "usa PyTorch": ahora prefiere `faster-whisper`.
- La lista de módulos no incluye `transcriber.py`, `splitting.py`, `text_utils.py` ni `notifier.py`.
- El `.env` no menciona `PART_MAX_SECONDS`, `SHOW_PART_LABEL`, `SCHEDULER_HOURS`,
  `SCHEDULER_TIMEOUT_HOURS` ni `NOTIFY_WEBHOOK_URL`.
- La regla del título (primera línea de más de 150 caracteres) y los emojis.

### Opciones

- **A. Repartir por función (recomendada).** `README.md` corto (qué es, inicio rápido, enlaces),
  `GUIA_DE_USO.md` como único manual de uso y `docs/DESARROLLO.md` con estructura, decisiones, tests y
  build del .exe. Los README de `data/` se reducen a unas líneas con enlace.
- **B. Un solo `README.md` con índice.** Lo más simple, pero se vuelve largo y no se puede entregar solo
  el manual con el .exe.
- **C. Carpeta `docs/` con un archivo por tema** (instalación, configuración, YouTube, programador,
  problemas, desarrollo) y el README como índice. Escala mejor, con más archivos.
- **D. Complemento a cualquiera.** La referencia de configuración vive solo en `.env.example` y la app
  tiene un menú Ayuda que abre la guía (el README del repositorio no viaja con un .exe).

### Plan con la opción A

| Contenido | Destino |
|---|---|
| Qué es + inicio rápido | `README.md` (unas 40–60 líneas) |
| Instalación y requisitos | `GUIA_DE_USO.md` |
| Preparar historias | `GUIA_DE_USO.md` (los README de `data/` apuntan allí) |
| Configuración (`.env`) | `GUIA_DE_USO.md` y `.env.example` |
| YouTube | `GUIA_DE_USO.md` (una sola sección) |
| Programador | `GUIA_DE_USO.md` |
| Solución de problemas | `GUIA_DE_USO.md` |
| Estructura, decisiones, tests, build | `docs/DESARROLLO.md` |
| Hoja de ruta | `ROADMAP.md` |

**Regla:** cada dato en un solo sitio y los demás lo enlazan.

---

## 7. Decisiones abiertas

1. **¿Solo para ti o para repartir el .exe?**  Define si merece la Fase A–D o basta un acceso directo. El .exe seria para mi y mis amigos tambien lo estoy subiendo a git hub de forma publica y me gustaria que la gente que encuentre mi git hub lo pudiera descargar y usar
2. **¿Partes de ~55 s o hasta 3 minutos?** Decisión de contenido (P4). Dependiendo del numero de caracteres es de un tiempo o otro la cosa es que si se hace un video de un 89 segundos se suba el video tal cual y si no se parta el video en varias partes de MINIMO 45 segundos
3. **¿Programador en ventana o tarea de Windows?** (sección 2, punto 4). Me gustaria que tuviese las dos opciones
4. **¿YouTube o solo local por ahora?** Condiciona la cuota y la privacidad (P5). por ahora solo local
5. **¿Opción A, B o C para la documentación?** (sección 6). Opcion A
6. **¿Mantener el motor antiguo (MoviePy) durante la transición del render?** SI

## Orden sugerido

1. Sección 2 (instalar bien `faster-whisper`, mirar un vídeo, commit, elegir programador).
2. P1 documentación + P7 pequeños arreglos.
3. P2 candado de pipeline.
4. P3a/P3b ganancias rápidas de render, luego P3c si sigue siendo lento.
5. P6 limpieza y P5 si vas a usar YouTube.
6. Fase A del .exe (preparar el código), y las fases B–D solo si decides repartirlo.
