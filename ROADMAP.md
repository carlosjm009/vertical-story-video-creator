# Hoja de ruta — Vertical Story Video Creator

> Documento vivo. Marca `[x]` cuando algo esté hecho. Las estimaciones de tiempo son
> orientativas, no compromisos. Última revisión: 2026-12-14.

Índice: [1. Estado actual](#1-estado-actual) · [2. Siguiente paso](#2-siguiente-paso) ·
[3. Pasos priorizados](#3-pasos-priorizados) · [4. Ideas pendientes](#4-ideas-pendientes-backlog) ·
[5. Plan para el .exe](#5-plan-para-convertirlo-en-exe) · [6. Documentación](#6-documentación) ·
[7. Decisiones tomadas](#7-decisiones-tomadas)

---

## 1. Estado actual

### Actualización del 14 de diciembre de 2026

- [x] **Lectura actual del `.env` por ciclo.** La GUI y el programador preparan el entorno del
  subproceso para que `main.py` lea el archivo vigente en cada ciclo, incluidas las claves borradas o
  comentadas. Se conservan las variables externas al archivo. `tests/test_config.py` cubre este
  comportamiento. Las opciones del propio programador siguen requiriendo reinicio.
- [x] **Limpieza sin borrado automático documentada.** `.env.example`, la guía y esta documentación
  describen `ARCHIVE_USED_FILES` y el movimiento a `assets/usadas/`; se quitaron las referencias
  obsoletas a `CLEANUP_DAYS` y `CLEANUP_OUTPUT_DAYS`.
- [x] **Pestaña Archivos actualizada.** Al terminar un ciclo refresca el resumen de `usadas/` y la
  lista de vídeos finales; permite seleccionar varios para moverlos a `usadas/videos/` al marcarlos
  como subidos, y abrir `assets/usadas/`. El contenido tiene desplazamiento vertical; la ventana abre
  en 900×650 y su mínimo configurado es 800×550.
- [x] **Licencia y dependencias.** MIT es la licencia vigente y sustituyó a la decisión histórica de
  GPL-3.0. `THIRD_PARTY_NOTICES.md` distingue la licencia BSD-3-Clause del código de PyAV 15.1.0 de
  las bibliotecas GPL incluidas en la wheel instalada. Se confirmó que `ffmpeg-python` no se usa y se
  retiró de `requirements.txt`, `requirements.lock.txt` y las tablas de licencias.
- [x] **Limpieza de código y referencias.** Se quitó el alias no usado `CLIENT_SECRETS_FILE` (se
  conserva `YOUTUBE_CLIENT_SECRETS_FILE`), el parche antiguo de `PIL.Image.ANTIALIAS` y la referencia
  obsoleta de `modules/publisher.py` a `data/README.md` (ahora remite a `GUIA_DE_USO.md`, sección 8).
  También se corrigió el mensaje de vaciado para nombrar `usadas/`. `texto_completo` y `length` siguen
  en `story_loader.py` porque los usan los tests.
- [x] **Limpieza local autorizada.** Se retiraron los archivos compilados, restos `~v` del entorno
  virtual, vídeos temporales de prueba y MP3 antiguos indicados durante la tarea. No se modificaron
  `data/` ni los vídeos finales de `assets/output/`.
- [x] **Pruebas automatizadas:** `compileall` correcto y `unittest discover` con 145 tests correctos
  y 1 omitido en Windows.
- [ ] **Revisión visual de la GUI pendiente.** No se pudo inspeccionar una ventana de aplicación en
  esta sesión; falta comprobar la pestaña Archivos a 900×650 y al tamaño mínimo, además del título,
  «Acerca de» y las notificaciones de Windows. La configuración de dimensiones y desplazamiento está
  en el código, pero no se afirma que la revisión visual se haya completado.
- [ ] **Decisión de organización pendiente:** `test_subtitles.py` y `probar_etiqueta_partes.py` siguen
  en la raíz; se recomendó valorar moverlos a `tools/`, pero no se trasladaron.

### Hecho entre el 18 y el 22 de noviembre de 2026

- [x] **P6 (limpieza automática) implementada y subida** (18/11, 16 archivos): `modules/cleanup.py`,
  `tests/test_cleanup.py`, `probar_etiqueta_partes.py` y cambios en `config.py`, `main.py`,
  `splitting.py`, `video_editor.py` y la documentación. Ese mismo commit borró del repositorio los dos
  PDF de la raíz.
- [x] **Suite completa ejecutada en tu Windows (18/11):** 136 tests, todo OK y 1 omitido
  (`test_symlinks_are_ignored`, porque Windows sin permisos de administrador no deja crear enlaces
  simbólicos; no es un fallo).
- [x] **Traceback completo de los transcriptores** (`exc_info=True` en `modules/transcriber.py`).
- [x] **Historial de git revisado (18/11):** solo contenía los dos PDF (`bot de crear videos programado con
  chat.pdf` y `proyecto de aoutomatizacion de videos.pdf`). **Nunca hubo** `.env`,
  `data/client_secrets.json` ni `data/youtube_token.json` en ningún commit, así que no hay que cambiar
  ninguna clave.
- [x] **PDF eliminados del historial de git (22/11).** Primero se hizo una copia de seguridad
  (`D:\carlos\programar\reddit_video_bot_backup.git`, clon `--mirror`). El primer intento de
  `git filter-repo` falló porque la carpeta `Scripts` de Python no estaba en el `PATH` y no cambió nada;
  el segundo, con la carpeta añadida al `PATH` de la sesión, reescribió los 21 commits (`HEAD` pasó de
  `2287f17` a `87fa1f3`) y `git push --force --all` actualizó `main` en GitHub. `git log --all --oneline
  -- "*.pdf"` ya no devuelve nada. **Todos los hashes de commit cambiaron**: los que aparecen en este
  documento (`2287f17`, `c0964e2`...) son los antiguos.
  - **`filter-repo` hace un `reset --hard`:** descartó los cambios sin commit que había en ese momento
    (el `exc_info=True` y la actualización de este documento). Se rehicieron el 22/11; recuérdalo si
    vuelves a reescribir el historial: haz commit antes.
  - Los avisos sobre `refs/codex/turn-diffs/...` ("Unexpected object of type tree, skipping") son
    referencias locales internas de la herramienta de agente, no son ramas y no se suben a GitHub;
    `filter-repo` las saltó y no afectan.
  - GitHub puede seguir sirviendo los commits antiguos por su hash directo durante un tiempo, y
    cualquier clon anterior conserva el historial viejo. Para garantizar que no queden antes de
    publicar, lo más seguro es subir el historial ya limpio a un repositorio nuevo.
  - La copia de seguridad `reddit_video_bot_backup.git` **sigue conteniendo los PDF**: guárdala fuera
    de cualquier carpeta que se suba, o bórrala cuando ya no la necesites.
- **Avisos "LF will be replaced by CRLF" al hacer `git add`:** son normales en Windows y no hay que
  hacer nada.

- [x] **Push confirmado (22/11):** `git push --set-upstream origin main` subió `cf9dcc5` (documentación y
  `exc_info=True`). `HEAD` y `origin/main` coinciden, `git status -sb` limpio y
  `git log --all --oneline -- "*.pdf"` sin resultados.
- [x] **`.env` revisado (22/11):** tiene `SINGLE_VIDEO_MAX_SECONDS=70` y `PART_MAX_SECONDS=70` (no los 90 por
  defecto), lo que explica las partes de ~67 s del ciclo del 16/11. `PART_MIN_SECONDS=45` es correcto. La
  limpieza ya no usa `CLEANUP_*`: `ARCHIVE_USED_FILES` vale `true` por defecto. En aquella revisión tampoco
  definía `RENDER_*`, así que regían `RENDER_PRESET=veryfast` y `RENDER_CRF=18`. **Decidido (22/11):** el usuario
  mantiene 70 s (`SINGLE_VIDEO_MAX_SECONDS=70`, `PART_MAX_SECONDS=70`); el `.env` no cambia.
- [x] **Licencia inicial elegida (22/11): GPL-3.0; después sustituida por MIT.** La decisión original y
  los cambios de documentación de ese día se conservan como historial; la licencia vigente es la de
  `LICENSE` (MIT), reflejada también en `README.md`. `THIRD_PARTY_NOTICES.md` resume las licencias según
  los metadatos de los paquetes. **Pendiente de comprobar antes del .exe:** la licencia del ffmpeg que
  incluye `imageio-ffmpeg`, la de los modelos de Whisper y la de `regex` (CNRI-Python).
- [x] **Repositorio nuevo decidido (22/11):** `vertical-story-video-creator` (privado y vacío al crearlo).
  **Hecho (22/11):** creado en GitHub, commit `6d2a399` y `main` subido
  (`origin` apunta ya al repo nuevo, 221 objetos, `git status -sb` limpio). Sigue **privado**. El repo
  antiguo `automatizador-de-subida-de-tiktok` sigue existiendo con los commits viejos: bórralo o déjalo
  privado antes de hacer público el nuevo. **Documentación renombrada y con la licencia (22/11):** `README.md`,
  `GUIA_DE_USO.md`, `docs/DESARROLLO.md` y este documento usan ya "Vertical Story Video Creator" y
  mencionaban la licencia inicial GPL-3.0; posteriormente se actualizaron a MIT. Documentación subida
  (commit `255d316`).
  **Nombre en el código (22/11):** `gui.py` (docstring, título de la ventana y "Acerca de") y
  `modules/notifier.py` (`APP_TITLE`) usan el nombre nuevo. "Acerca de" muestra actualmente la licencia MIT.
  **Comprobado por Claude en Linux (25/11, clon de `255d316` + los mismos cambios):** `compileall` sin
  errores, 136 tests OK (sin omitidos: el de enlaces simbólicos sí corre en Linux) y ningún "Reddit Story
  Video Bot"/"Reddit Video Bot" en `.py`, `.bat`, `.ps1` ni `.env.example`. No se pudo probar la GUI (sin
  Tkinter en ese entorno). **Falta probar por tu lado:** abrir la GUI y comprobar visualmente el título,
  *Ayuda > Acerca de* y una notificación de Windows (por ejemplo `run_scheduler.py --once`). La tarea de
  Windows sigue llamándose `RedditVideoBot` y la carpeta local `reddit_video_bot`; no hace falta cambiarlas.

**Sigue pendiente de ciclos anteriores:** ver el `📦` (movido a `usadas/`) en el log de un ciclo real;
probar
`probar_etiqueta_partes.py` con Impact y tu ffmpeg (P7); medir `RENDER_CRF=22` y valorar P3c; decidir cuándo hacer
público el repo nuevo (y borrar o dejar privado el antiguo).

### Hecho (8–11 de noviembre de 2026)

- [x] **Título mal calculado.** Si la primera línea del `.txt` tiene más de 150 caracteres, o no hay
  cuerpo aparte, el título se genera a partir del nombre del archivo y **no se narra**
  (`modules/text_utils.py`, usado por `story_loader.py`, `tts.py` y `main.py`).
- [x] **Emojis.** Se quitan del título y del cuerpo antes de generar la voz.
- [x] **Troceado por frases y duración configurable.** Un vídeo de hasta `SINGLE_VIDEO_MAX_SECONDS`
  (90 s) sale entero; si dura más, se divide en el menor número de partes posible, de
  `PART_MIN_SECONDS` a `PART_MAX_SECONDS` (45–90 s), con cada corte en un final de frase cercano al
  reparto equilibrado y "Parte X/Y" arriba de cada parte (`modules/splitting.py`, `video_editor.py`).
- [x] **Programador.** Recuerda la última ejecución (`data/scheduler_state.json`), no lanza nada si no
  hay historias, avisa una sola vez, mata ejecuciones de más de 3 h, tiene `--once`/`--now`/`--hours`,
  escribe en `logs/scheduler.log` y usa un bloqueo para no duplicarse. Hay también
  `instalar_tarea_programada.ps1` y avisos por notificación de Windows y webhook opcional.
- [x] **`faster-whisper`** como transcriptor preferido (con respaldo a `openai-whisper`),
  `requirements.txt` con rangos y `requirements.lock.txt` con versiones exactas.

### Hecho el 12 de noviembre de 2026

- [x] **Sección 2 anterior completada** (confirmado por el usuario): `faster-whisper` instalado en el
  `.venv`, vídeo revisado, commit, programador elegido e historias añadidas.
- [x] **Documentación revisada y alineada con el código** (P1): `README.md` corto, `GUIA_DE_USO.md` como
  manual único, `docs/DESARROLLO.md` para desarrolladores y README de `data/` reducidos a un enlace.
  Detalle en la [sección 6](#6-documentación).
- [x] **Pequeños arreglos (P7):** el aviso de que falta `faster-whisper` ya indica el motivo y el
  comando de instalación; el `--once` con otro ciclo en marcha ya registra un aviso informativo y sale
  con código 0; el `.ps1` se guarda con BOM UTF-8.
- [x] **Tests nuevos (P7):** 44 tests en `tests/test_story_loader.py`, `tests/test_scheduler.py` y
  `tests/test_config.py`. Ejecutados por el usuario: todo en verde.
- [x] **Candado a nivel de pipeline (P2), código y tests escritos:** `modules/pipeline_lock.py` (bloqueo
  del sistema operativo sobre `data/pipeline.lock`, que Windows libera solo si el proceso muere), usado
  por `main.py` (código de salida `3` si ya hay otra ejecución), `gui.py` (avisa y no arranca),
  `run.py` y `run_scheduler.py` (espera sin contarlo como fallo). Añade 16 tests en
  `tests/test_pipeline_lock.py` (incluida una prueba con un proceso real que muere sin soltar el candado)
  y 5 en `tests/test_scheduler.py`. Tests ejecutados en verde y documentación actualizada; queda la
  prueba manual con la GUI y el programador (sección 2).
- [x] `run_scheduler.py` ya no se relanza con el Python del `.venv` al **importarlo** (solo al ejecutarlo
  como script), para poder probarlo sin efectos secundarios.

### Resuelto el 15/11: `faster-whisper` fallaba y el bot usaba `openai-whisper`

- [x] **Causa:** `faster-whisper 1.2.1` llama a `av.open(..., metadata_errors="ignore")` y `av 19.0.2`
  (PyAV) ya no acepta ese argumento (`TypeError` al decodificar el audio). El bot lo registraba como
  "faster-whisper falló" y seguía con `openai-whisper`, así que los vídeos salían bien pero más lento.
- [x] **Arreglo:** `pip install --only-binary=:all: "av<16"` (queda `av 15.1.0`). Comprobado con un audio
  real: 25 segmentos transcritos sin errores. `av<16` añadido a `requirements.txt` con un comentario.
- [x] **Lock regenerado (15/11):** `requirements.lock.txt` incluye `av==15.1.0` y `faster-whisper`;
  `openai-whisper` aparece una vez como alternativa. Las carpetas sobrantes `~v` y
  `~v.libs` de `.venv\Lib\site-packages\` se eliminaron el 14/12.
- [x] **Hecho (22/11):** el traceback completo se registra cuando un transcriptor falla
  (`exc_info=True` en `modules/transcriber.py`); sin él, este fallo costó varias pruebas diagnosticarlo.

### Comprobado en los logs del 12/11 (prueba del candado, P2)

Según `logs/bot_20261112.log`, `logs/scheduler.log` y `data/run_status.json` (15:56–15:57):

- [x] **Segunda ejecución rechazada:** con el pipeline en marcha (PID 5740), otro intento registró
  "Ya hay una ejecución del pipeline en curso" y no arrancó.
- [x] **El programador espera sin contarlo como fallo:** `scheduler.log` anotó "Toca ejecutar, pero Ya hay
  una ejecución del pipeline en curso... Se reintentará" y `scheduler_state.json` no cambió
  (`last_run_at` sigue en 11/11 09:57, `consecutive_failures` 0).
- [x] **Cancelar desde la GUI funciona:** `run_status.json` quedó en `cancelled` a las 15:57:35.
- [ ] **Sin confirmar:** que tras cancelar se pueda volver a generar sin borrar nada. No hay ningún log
  posterior al 12/11, así que falta esa última comprobación.
- Efecto colateral visible: el ciclo cancelado dejó un MP3 huérfano en `assets/audio/` y descargó un
  gameplay nuevo (`PjnNBrR0rr0.mp4`); la historia sigue pendiente. Es un ejemplo real de lo que P6
  debería limpiar.

### Comprobado en el ciclo del 15/11 (18:28–18:53)

Según `logs/bot_20261115.log`:

- [x] **Ciclo completo correcto** con una historia de 170,8 s: 2 partes de 86,0 y 84,8 s (dentro de
  45–90 s), publicación local y historia movida a `usadas/`.
- [x] **Respaldo de transcripción:** `faster-whisper` falló con `open() got an unexpected keyword argument
  'metadata_errors'` (PyAV 19 incompatible) y el bot siguió con `openai-whisper` (~25 s). Solucionado
  pasando a una versión anterior; `requirements.txt` ya recoge `av<16` (con av 15.1.0 funciona).
  Confirmado el 15/11: `av` 15.1.0 instalado (requerido por `faster-whisper`).
- [x] **Confirmado por el usuario (15/11, ~23:57–23:59):** cancelar desde la GUI y volver a generar
  arranca un ciclo nuevo desde cero sin borrar nada. Antes, el ciclo de las 18:17 se cortó tras empezar
  el audio, sin error ni resultado, y
  el de las 18:28 arrancó sin problemas. Es un indicio de que relanzar tras cancelar funciona (último
  punto de P2), y ahora está confirmado a mano.
- **Defecto detectado:** la historia «Parte 2» tomó como título `- **Parte 2:** Me trataron como...`
  (viñeta y negrita de Markdown en la primera línea del `.txt`) y se habría narrado con esos símbolos.
  Corregido en `clean_text_for_tts` (ver P7).

### Comprobado en el ciclo del 16/11 (00:00–00:51): primera medición con `veryfast`

Según el log de ese ciclo (historia «En el que el marido de OOP…», 468,5 s de vídeo, x264 `veryfast`, CRF 18):

| Fase | 15/11 (`medium`, 170,8 s) | 16/11 (`veryfast`, 468,5 s) |
|---|---|---|
| Transcripción | ≈25 s (con `openai-whisper`) | 1 min 25 s (`faster-whisper`) |
| Render del vídeo maestro | 18 min 21 s (≈6,4 s por s de vídeo) | 43 min 44 s (≈5,6 s por s) |
| Troceado | 5 min 20 s (≈1,9 s por s) | 5 min 02 s en 7 partes (≈0,65 s por s) |
| Ciclo completo | 25 min 30 s (≈9,0 s por s) | 51 min 38 s (≈6,6 s por s) |

- [x] **Ciclo completo correcto:** 7 partes de entre 62,2 y 68,6 s, publicación local e historia movida a
  `usadas/`. `faster-whisper` funcionó sin recurrir al respaldo (con `av` 15.1.0).
- **Lectura de los tiempos (una sola medición, otra historia y otra carga del PC: no concluyente):** el
  troceado es unas 3 veces más rápido por segundo de vídeo, pero el render maestro solo mejora ≈13 %, así
  que el cuello de botella es MoviePy componiendo los fotogramas y no x264. Eso refuerza P3c (ffmpeg
  directo) frente a seguir ajustando el preset. Falta probar `RENDER_CRF=22` y comparar tamaños.
- [x] **Resuelto (22/11):** con `PART_MAX_SECONDS=90`, 468,5 s darían 6 partes y salieron 7 de ≈67 s porque
  el `.env` tenía `PART_MAX_SECONDS=70` (y `SINGLE_VIDEO_MAX_SECONDS=70`). El troceado funcionaba bien;
  era configuración. El usuario decidió mantener 70 s (22/11).
- **Fondo agotado:** el gameplay llegó a 600,0 s de 600,0 s y el tramo (429,3 s) fue más corto que el audio,
  así que se repitió ≈39 s en bucle. El próximo ciclo archivará ese vídeo y descargará otro (necesita red y
  Deno).
- **Título y antes del cambio de etiquetas:** la historia salió con título `Dec 24, 2022` (la fecha de
  cabecera del post, que se narra y saldría en cada etiqueta de parte) y el `.txt` estaba en inglés. Hay que
  poner un título real en la primera línea y usar la traducción. Además, ese ciclo arrancó antes del cambio
  del título en las etiquetas, así que sus partes llevan solo «Parte X/Y».

### Comprobado en un ciclo real (11/11, 09:57–10:16)

- El pipeline completo funcionó: historia → voz → subtítulos → troceado → publicación local → historia
  movida a `usadas/`.
- El troceado hizo lo esperado con el límite de 55 s que había entonces: un vídeo de 66,2 s salió en 2
  partes con el corte en **54,1 s** (final de frase). Con los valores actuales (90/45/90) ese mismo
  vídeo saldría entero.
- El programador avisó al terminar la última historia pendiente y fijó la próxima ejecución a las 17:57.
- `compileall` sin errores y los 23 tests de entonces en verde.

### Problemas abiertos

1. **Este ciclo fue más lento que el del 8 de noviembre.**

   | Fase | 8/11 (68,5 s de vídeo) | 11/11 (66,2 s de vídeo) |
   |---|---|---|
   | Render del vídeo maestro | 10 min 23 s | 13 min 49 s |
   | Troceado | 1 min 54 s | 3 min 50 s |
   | Ciclo completo | 13 min 06 s | 18 min 34 s |

   Puede ser carga puntual del PC (se instalaban paquetes) o el filtro de la etiqueta, que obliga a
   recodificar con un filtro de vídeo. No es concluyente: hay que medir más ciclos (P3).

   **Dato del 15/11:** 170,8 s de vídeo con render maestro de 18 min 21 s (≈6,4 s de render por segundo
   de vídeo, frente a ≈9 y ≈12,5 s en los ciclos anteriores), troceado de 5 min 20 s y ciclo completo
   de 25 min 30 s. Por segundo de vídeo fue el más rápido, lo que apunta a que el 11/11 fue carga
   puntual; aun así el coste total sigue alto (P3).

   **Dato del 16/11 (`veryfast`):** 468,5 s de vídeo con render maestro de 43 min 44 s (≈5,6 s por segundo de
   vídeo), troceado de 5 min 02 s y ciclo completo de 51 min 38 s (≈6,6 s por segundo de vídeo, frente a
   ≈9,0 el 15/11). Ver la tabla de la sección 1.
2. **Los vídeos pesan mucho.** Una historia de 66 s ocupa unos 109 MB y las de 147 s unos 200 MB. A tres
   ciclos al día son unos 0,3–0,6 GB diarios (10–18 GB al mes) más los audios. Los vídeos finales no se
   borran solos: se mueven a `usadas/videos/` cuando los marcas como subidos (P6).
3. ~~**Comprobación manual de P2**~~ — **resuelta el 15/11:** la segunda ejecución se rechaza y el
   programador espera sin fallar (logs del 12/11) y, tras cancelar desde la GUI, se puede volver a generar
   sin intervención (confirmado por el usuario).

4. ~~**`requirements.lock.txt` desactualizado**~~ — **resuelto el 15/11:** regenerado con `pip freeze` desde
   el `.venv` que ya funciona con `faster-whisper` y `av` 15.1.0 (antes listaba `openai-whisper` dos veces
   y no incluía `av`).

*Resueltos el 12/11:* `faster-whisper` en el entorno equivocado, programador sin elegir, sin historias
pendientes, etiqueta "Parte X/Y" sin comprobar a simple vista y ejecuciones simultáneas de GUI, `run.py`
y programador (P2, probado a mano el 12/11 y el 15/11).

---

## 2. Siguiente paso

Unos 10 minutos, sin cambios de código. Los tests y la documentación de P2 ya están validados y los
logs del 12/11 cubren casi toda la comprobación manual; queda lo siguiente:

1. **Tests ejecutados:** los 16 de `tests/test_pipeline_lock.py`, los 5 nuevos de
   `tests/test_scheduler.py` y la suite completa pasan (91 tests el 15/11; **136 el 18/11**, con 1 omitido por los enlaces
   simbólicos de Windows). Uno de los tests arranca un proceso
   de verdad para verificar que Windows libera el candado:

   ```powershell
   Set-Location D:\carlos\programar\reddit_video_bot
   .\.venv\Scripts\python.exe -m compileall -q .
   .\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
   ```

2. ~~**Terminar la prueba del candado**~~ — **hecho el 15/11** (la cancelación y el relanzado desde la GUI
   funcionan; lo de abajo se conserva como referencia):
   1. ~~Generar vídeo desde la GUI, con una segunda ejecución rechazada y el programador esperando.~~
   2. Pulsa **Cancelar** en la GUI (hecho) y **vuelve a generar**: debe arrancar sin borrar nada a mano.
      Confirmado el 15/11. Si además quieres cerrar el paso `run.py`, comprueba el código
      de salida: `.\.venv\Scripts\python.exe run.py; $LASTEXITCODE` debe dar `3` con otro ciclo en marcha.
3. ~~Regenerar `requirements.lock.txt` y hacer commit~~ — **hecho el 15/11** (commit `c0964e2`, subido a
   `origin/main`, con 7 archivos; los 21 tests de `test_text_utils` pasan).
4. **Antes de hacer público el repositorio** (el 15/11 sigue siendo **privado**, así que no hay prisa, pero
   esto va antes de abrirlo), comprobar que nunca se subieron secretos ni datos:

   ```powershell
   git ls-files | Select-String -Pattern '\.pdf$|^data/|^\.env$|client_secrets|youtube_token'
   git log --all --oneline -- .env data/client_secrets.json data/youtube_token.json "*.pdf"
   ```

   La primera orden solo debería listar `data/README.md` y `data/stories/README.md`. La segunda no
   debería devolver nada. Si devuelve commits, hay que limpiar el historial **antes** de publicar.
   **Estado (22/11): hecho.** La comprobación mostró solo dos PDF en el historial (sin secretos), se hizo
   copia de seguridad y se limpiaron los PDF del historial con `git filter-repo` (detalle y avisos en
   la [sección 1](#1-estado-actual)). Comandos que funcionaron, como referencia (la carpeta `Scripts` se
   añade al `PATH` solo para esa sesión de PowerShell; **haz commit de todo antes**, porque
   `filter-repo` descarta los cambios sin commit):

   ```powershell
   Set-Location D:\carlos\programar\reddit_video_bot
   $env:Path += ";C:\Users\carlos\AppData\Local\Python\pythoncore-3.14-64\Scripts"
   git filter-repo --path "bot de crear videos programado con chat.pdf" --path "proyecto de aoutomatizacion de videos.pdf" --invert-paths --force
   git remote add origin https://github.com/carlosjm009/automatizador-de-subida-de-tiktok.git
   git push --force --all
   git log --all --oneline -- "*.pdf"   # no debe devolver nada
   ```

   Decidido el 22/11: se publica un repositorio nuevo con el historial
   limpio (GitHub puede conservar un tiempo los commits antiguos accesibles por su hash).
5. ~~**Elegir una licencia**~~ — resuelto: la licencia vigente es MIT; sustituyó la decisión inicial por
   GPL-3.0 (decisión 7).

---

## 3. Pasos priorizados

Cada punto indica por qué importa, cómo abordarlo, cuánto cuesta y cuándo se da por hecho.

### P1. Reorganizar la documentación — hecho

Ver la [sección 6](#6-documentación). Mantén la regla de "cada dato en un solo sitio".

### P2. Candado a nivel de pipeline — hecho (queda el opcional de `scheduler.lock`)

- **Por qué:** antes el bloqueo solo protegía al programador contra otro programador. Pulsar "Generar
  vídeo" en la GUI, o lanzar `run.py`, con el programador ejecutando permitía que dos procesos
  procesaran la misma historia y el mismo tramo de gameplay.
- **Hecho:** `modules/pipeline_lock.py` con bloqueo del sistema operativo (`msvcrt.locking` en Windows,
  `fcntl.flock` en otros sistemas) sobre `data/pipeline.lock`, sin criterio de fechas ni bloqueos
  "huérfanos". `main.py` lo toma al empezar y sale con `EXIT_BUSY` (3) si ya está ocupado, la GUI avisa
  antes de arrancar y el programador espera sin contarlo como fallo ni tocar su estado.
- **Pendiente:**
  - [x] Ejecutar los tests nuevos (sección 2, paso 1): 91 pruebas en verde.
  - [x] Probarlo a mano con la GUI y el programador a la vez: rechazo de la segunda ejecución y espera
    del programador confirmados en los logs del 12/11.
  - [x] Confirmado el 15/11 por el usuario: tras **Cancelar** se puede volver a generar sin borrar nada (sección 2, paso 2).
  - [x] Actualizar la documentación (sección 6).
  - [ ] Opcional: `data/scheduler.lock` (un programador frente a otro) sigue usando el criterio de
    "modificado hace menos de 5 minutos". Podría usar también `PipelineLock` y desaparecer el consejo de
    "espera 5 minutos o borra el archivo" de la guía.
- **Hecho cuando:** lanzar una segunda ejecución mientras hay una en curso se rechaza con un mensaje
  claro, y tras matar el proceso se puede volver a lanzar sin borrar nada a mano. Los tests cubren el
  segundo punto con un proceso real; la prueba con la GUI se hizo el 15/11.

### P3. Acelerar el render

El render de MoviePy compone cada fotograma 1080×1920 con cientos de clips de texto. Eso, y no Whisper,
es lo que tarda: unos 10–14 minutos para algo más de un minuto de vídeo.

- **Estado (18/11): P3a y P3b implementados y con una primera medición (ciclo del 16/11, sección 1): el render maestro casi no mejoró (≈13 % por segundo de vídeo) y el troceado sí (≈3×). Lo que tarda sigue siendo MoviePy, así que ahora importa más P3c.** `RENDER_PRESET` (por defecto `veryfast`) y
  `RENDER_CRF` (por defecto `18`) se leen del `.env`, se validan en `config.py` y se aplican al render
  maestro y al troceado; el log de `[4.4]` muestra los valores usados. Antes: `medium` y CRF 18 fijos.
  **Para medir:** con la misma historia (en la GUI, *Mover a pendientes*; consume otro tramo de
  gameplay), compara tiempo y tamaño con `RENDER_PRESET=medium` frente a `veryfast`, y luego prueba
  `RENDER_CRF=22`. Anota los resultados en la tabla de la sección 1. Los tests nuevos de `test_config.py`
  pasan (ejecutados el 15/11).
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
    versión actual. **Decisión tomada:** conservar el camino antiguo tras un ajuste
    (`RENDER_ENGINE=moviepy|ffmpeg`) hasta fiarse del nuevo.
- **Hecho cuando:** un vídeo de ~1 minuto tarda claramente menos de lo actual y los subtítulos se ven
  igual.

### P4. Decidir la duración de las partes — decidido, falta probar en YouTube

- **Decisión:** vídeos de 90 s o menos, enteros; si no, partes de **mínimo 45 s**. Es justo lo que hace
  la configuración por defecto desde el 12/11 (`SINGLE_VIDEO_MAX_SECONDS=90`, `PART_MIN_SECONDS=45`,
  `PART_MAX_SECONDS=90`). Comprueba que tu `.env` no conserve los 55 s antiguos.
- **Pendiente (cuando publiques en YouTube):** YouTube Shorts admite hasta **3 minutos** desde octubre de
  2024 (vertical o cuadrado). Probar `PART_MAX_SECONDS=180` y fijarse en la retención, no solo en las
  visualizaciones. TikTok tiene sus propios límites: compruébalos antes de fijar un valor único. El
  troceado por frases ya funciona con cualquier valor entre 20 y 180.

### P5. YouTube: cuota y privacidad — aparcado (por ahora solo local)

- **Cuota:** la cuota por defecto permite unas **6 subidas al día**. Con ciclos cada 8 horas (3 al día) y
  2–3 partes cada uno hay 6–9 subidas: se agotaría. Opciones: partes más largas (P4), ciclos cada 12
  horas, o solicitar más cuota a Google.
- **Privacidad:** `privacyStatus` está fijo en `unlisted` en `modules/publisher.py`. Conviene
  `YOUTUBE_PRIVACY=unlisted|private|public` en el `.env`, y también la descripción y las etiquetas
  configurables.
- **Verificación de la API:** los proyectos sin verificar pueden forzar que los vídeos queden privados.
  Documentado en la guía; hay que tenerlo en cuenta antes de planificar publicaciones públicas.
- **Esfuerzo:** 1–2 horas para lo configurable. La cuota es un trámite con Google.

### P6. Limpieza automática de archivos — implementada (18/11)

- **Por qué:** `assets/audio/`, `assets/output/` y los masters huérfanos crecen sin parar (ver el
  problema 2 de la sección 1). Un `_master.mp4` a medias se queda si se cancela un render.
- **Cómo:** `modules/cleanup.py` que, al terminar cada ciclo, MUEVE (no borra) a `assets/usadas/`
  los audios, los maestros huérfanos de más de 1 día y los temporales de `assets/tmp/` de más de 1 día.
  `ARCHIVE_USED_FILES=true` en `.env` (por defecto). La GUI avisa de cuánto ocupa `usadas/` al abrir
  y al terminar cada ciclo, y desde la pestaña Archivos se puede vaciar `usadas/` o marcar vídeos
  finales como subidos (se mueven a `usadas/videos/`). Nada se borra sin que lo confirmes tú.
  Registrar lo movido y nunca tocar historias ni `data/`.
- **Ejemplo real (12/11):** un ciclo cancelado dejó un MP3 de 0 B en `assets/audio/` (la cancelación llegó mientras se generaba
  la voz). El 15/11 había 5 MP3 (7,6 MB), varios de ciclos cancelados: cada ciclo genera un audio nuevo
  con fecha y hora y no reutiliza el anterior. El archivo de usados contempla audios de ciclos cancelados
  o fallidos.
- **Estado (18/11): implementada.** `modules/cleanup.py` (`archive_used_files`, `mark_outputs_as_used`,
  `empty_used_folder`) se llama desde `main.py` al terminar cada ciclo, con el candado tomado; un fallo
  solo se registra. `ARCHIVE_USED_FILES` por defecto `true`. Tests en `tests/test_cleanup.py` y
  `test_config.py`; la suite completa (144 tests) pasa en Windows.
  **Hecho cuando:** tras varios ciclos, `assets/` deja de crecer indefinidamente y `usadas/` solo se vacía
  cuando tú lo decides desde la GUI.

### P7. Pequeños arreglos y tests — hecho

- [x] Registrar **por qué** falta `faster-whisper` (`modules/transcriber.py`).
- [x] En `--once`, bajar a nivel informativo el aviso de "ya hay otro programador" y salir con código 0.
- [x] Tests para `story_loader`, para `_is_due` y `check_and_run` del programador (con el pipeline
  simulado) y para `config` (`validate_backend_settings`, variables y `save_env_config`). Ejecutados:
  todo en verde.
- [x] Guardar `instalar_tarea_programada.ps1` con BOM UTF-8 para que Windows PowerShell 5.1 muestre bien
  las tildes.
- [x] Revisar `GUIA_DE_USO.md` (ver sección 6).
- [x] Limpieza de Markdown en el texto narrado (`clean_text_for_tts`: títulos `#`, viñetas, `**negrita**`,
  `*cursiva*`, enlaces, citas, líneas `---` y comillas invertidas; respeta asteriscos sueltos como
  `f*ck`), con 9 tests nuevos en `tests/test_text_utils.py`. Hecha el 15/11; los 21 tests del archivo pasan
  (ejecutados por el usuario). Además, `split_title_and_body` quita las marcas de Markdown de la primera
  línea, así que el título de publicación sale limpio (el nombre de los archivos sale del `.txt`, no del
  título). Cuatro tests nuevos en `SplitTitleAndBodyTests`, ejecutados el 15/11 con `test_story_loader` y
  `test_config`: todo OK. El título de
  publicación conserva los emojis; solo la voz los quita.
- [x] **Título de la historia en la etiqueta de cada parte** (16/11): cada parte lleva ahora el título
  (sin emojis, en hasta 3 líneas de 28 caracteres, acortado con "…" si no cabe) y "Parte X/Y" debajo.
  Ajuste `SHOW_PART_TITLE` (por defecto `true`). El texto se pasa a ffmpeg con `textfile` en
  `assets/tmp/` para que comillas, `:` o `%` no rompan el filtro, y si falla hay tres intentos: título +
  parte, solo parte, sin etiqueta. `part_title_lines` (en `splitting.py`) tiene 7 tests nuevos en
  `test_splitting.py`. Los 63 tests de `test_text_utils`, `test_splitting` y `test_config` pasan (ejecutados por Claude en su
  propio entorno el 18/11) y el filtro se probó en ffmpeg 6.1 sobre Linux, con rutas que imitan las de
  Windows y títulos con comillas, `:`, `%`, `\` y `;`: sin errores y con buena pinta (título de hasta 3
  líneas centrado y «Parte X/Y» debajo). **Pendiente:** verlo con la fuente Impact y tu ffmpeg de Windows, en un
  vídeo real, con
  `probar_etiqueta_partes.py` (ver la guía de desarrollo): hay que comprobar que el título cabe, no
  tapa nada y se lee bien, y ajustar `PART_LABEL_TITLE_FONT_SIZE` o `TITLE_LINE_WIDTH` si no.

---

## 4. Ideas pendientes (backlog)

Ordenadas dentro de cada área por valor aproximado.

**Contenido**
- Importar historias desde la GUI (pegar texto o URL) y guardarlas con el formato correcto.
- Traducción automática de historias en otro idioma, con revisión antes de narrar.
- Generación de título, descripción y hashtags para cada publicación.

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
- **Licencia** del repositorio (ver decisiones abiertas, sección 7).
- ~~Los dos PDF de la raíz~~ — hecho: se quitaron del repositorio (18/11) y de su historial (22/11) y
  `*.pdf` sigue excluido en `.gitignore`. Solo se conservan en la copia de seguridad; guárdalos fuera del
  repositorio.
- Control de versiones del propio bot (número de versión y registro de cambios).
- Cuando exista el .exe, publicarlo en **GitHub Releases** (no dentro del repositorio), con notas de
  versión y la suma SHA-256 del instalador.

**Riesgo de contenido**
- Historias de otros y gameplay ajeno pueden chocar con las políticas de contenido reutilizado y de
  monetización de las plataformas. No es un problema técnico, pero condiciona la estrategia. Y como el
  repositorio será público, conviene que el README siga avisando de ello.

---

## 5. Plan para convertirlo en .exe

Es viable, pero **no basta con ejecutar PyInstaller**: el código actual asume que existe Python, el
código fuente y una carpeta de proyecto escribible. Como la decisión es **repartirlo** (el repositorio, hoy privado, será
público y cualquiera debe poder descargarlo y usarlo), se aplican las fases A a D.

### Obstáculos del código actual

| # | Obstáculo | Por qué rompe | Solución |
|---|---|---|---|
| 1 | Rutas | `config.py` usa `Path(__file__).parent`; en un .exe eso apunta a una carpeta interna/temporal | Separar `RESOURCE_DIR` (solo lectura, dentro del paquete) de `APP_DIR` (datos del usuario: `.env`, `data/`, `assets/`, `logs/`) |
| 2 | Subprocesos | La GUI y el programador lanzan `python main.py`; en un .exe no hay Python ni `main.py` | Una entrada única con subcomandos: `RedditVideoBot.exe` (GUI), `--pipeline`, `--scheduler`, y un `launcher.py` que construya el comando (`sys.executable` si está empaquetado) |
| 3 | FFmpeg | `main.py` comprueba `ffmpeg` en el `PATH` | Incluir `ffmpeg.exe` junto al programa y resolverlo desde `config` |
| 4 | PyTorch | `openai-whisper` arrastra varios GB | Usar solo `faster-whisper` (usa PyAV para leer audio, así que tampoco necesita ffmpeg para transcribir). Fijar `av<16`: con PyAV 19.x falla (ver 15/11) |
| 5 | Modelo de Whisper | Se descarga en la primera ejecución a la caché del usuario | Incluir el modelo en el paquete o descargarlo a `APP_DIR` al primer arranque |
| 6 | Descarga de gameplays | `yt-dlp` necesita Deno (cientos de MB) | Hacerla opcional: el usuario añade sus vídeos, o la función avisa si falta Deno |
| 7 | Fuente | Se usa `C:\Windows\Fonts\Impact.ttf` | Impact no se puede redistribuir: incluir una fuente libre (por ejemplo Anton, licencia OFL) |
| 8 | Consola | Un .exe sin ventana no tiene `stdout` | El programador ya lo tolera; para la GUI, que lea el log del archivo o que el proceso del pipeline sea un ejecutable con consola oculta. **A validar en pruebas** |
| 9 | Actualizaciones | `edge-tts` y `yt-dlp` se rompen cada pocos meses y no se puede hacer `pip install -U` | Publicar versiones nuevas con frecuencia, o dejar `yt-dlp` como `.exe` externo que se actualiza solo |

### Fases

**Fase 0 — Decidir el alcance.** Decidido: se reparte (ver sección 7).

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
- [ ] D4. Publicar cada versión en GitHub Releases.

### Tamaño y licencias
- **Tamaño:** del orden de cientos de MB con `faster-whisper` y ffmpeg incluidos, y varios GB con
  PyTorch. Orden de magnitud: hay que medirlo.
- **FFmpeg:** las compilaciones con x264 son GPL. Al redistribuirlas hay que cumplir la licencia
  (aviso y acceso al código fuente).
- **Fuente:** sustituir Impact por una fuente libre (obstáculo 7).
- **Licencia del propio proyecto:** conviene elegirla antes de publicar el primer .exe, porque condiciona
  cómo se puede combinar con FFmpeg y el resto de dependencias.

---

## 6. Documentación

Resuelta el 12/11 con la **opción A** (reparto por función). Estado actual:

| Contenido | Dónde vive |
|---|---|
| Qué es + inicio rápido + avisos | `README.md` (corto) |
| Instalación, requisitos, entradas, configuración, ejecución, programador, YouTube, archivos de estado y problemas | `GUIA_DE_USO.md` (manual único) |
| Estructura, módulos, decisiones de diseño, algoritmo de troceado, tests y limitaciones | `docs/DESARROLLO.md` |
| Estado y próximos pasos | `ROADMAP.md` |
| Licencia y software de terceros | `LICENSE` (MIT) y `THIRD_PARTY_NOTICES.md` |
| Referencia de variables del `.env` | `GUIA_DE_USO.md` (sección 5) y comentarios de `.env.example` |
| Carpeta `data/` y carpeta de historias | `data/README.md` y `data/stories/README.md`, de pocas líneas y con enlace a la guía |

Comprobado el 12/11:

- La guía describe el troceado actual, `SCHEDULER_HOURS`, el comportamiento del programador,
  `faster-whisper`, la regla del título y los emojis, y todas las variables del `.env`.
- Los README de `data/` **sí se versionan**: `.gitignore` excluye el contenido de `data/` pero deja pasar
  esos dos archivos.
- `.env.example` remitía a `data/README.md` para YouTube; ahora remite directamente a la guía (sección 8).

**Documentación actualizada tras P2:**

- [x] `GUIA_DE_USO.md`, sección 6 (interfaz): quitar "todavía no impide que lances un vídeo mientras el
  programador está ejecutando uno. Evita hacer las dos cosas a la vez" y explicar que la GUI avisa y no
  arranca si ya hay una ejecución.
- [x] `GUIA_DE_USO.md`, sección 6 (terminal): `run.py` ahora termina también con código `3` si ya hay otra
  ejecución en curso.
- [x] `GUIA_DE_USO.md`, sección 6 (programador): añadir que espera a que termine otra ejecución del
  pipeline sin avisar ni contarla como fallo, y distinguir `scheduler.lock` (un programador frente a
  otro) de `pipeline.lock` (una ejecución a la vez, venga de donde venga).
- [x] `GUIA_DE_USO.md`, sección 9: añadir `data/pipeline.lock` a la tabla de archivos.
- [x] `GUIA_DE_USO.md`, sección 10: el mensaje "Ya hay una ejecución del pipeline en curso" se resuelve
  esperando; el candado de `pipeline.lock` lo libera Windows solo y no hay que borrarlo.
- [x] `docs/DESARROLLO.md`: añadir `pipeline_lock.py` al árbol y a la tabla de módulos, y
  `test_pipeline_lock.py` a la tabla de tests (y los tests nuevos de `test_scheduler.py`); mencionar el
  código de salida `3` en "Flujo del pipeline"; reescribir el punto "Bloqueo" de la sección del
  programador; quitar de "Limitaciones conocidas" "La interfaz no usa el bloqueo del programador"; y
  añadir el candado del sistema operativo a "Decisiones de diseño".
- [x] `.env.example` y `README.md` actualizados: `ARCHIVE_USED_FILES` y el archivado en `assets/usadas/`.

**Regla de mantenimiento:** cada dato vive en un solo sitio y los demás lo enlazan. Cuando cambie el
comportamiento (una variable nueva, otro valor por defecto), se actualizan `.env.example`, la tabla de
la sección 5 de la guía y, si afecta al diseño, `docs/DESARROLLO.md`.

**Actualizado el 22/11:** `GUIA_DE_USO.md` (tiempos de render medidos y qué hacer si `faster-whisper`
falla, con su `traceback` y el límite `av<16`) y `docs/DESARROLLO.md` (limitaciones, decisión sobre el
registro de errores del transcriptor y cómo reescribir el historial). `README.md` y `.env.example` ya
están al día (archivado automático, `ARCHIVE_USED_FILES`, `SHOW_PART_TITLE`, `RENDER_*`).

**Actualizado el 14/12:** la guía explica la recarga del `.env` en cada ciclo y las funciones de la
pestaña Archivos; `docs/DESARROLLO.md` describe el entorno de los subprocesos, la interfaz y sus tests;
`README.md` resume el archivado y el marcado múltiple de vídeos; `.env.example` aclara cuándo se
aplican los cambios. Esta hoja registra el trabajo y separa lo automatizado de la revisión visual
pendiente.

**Pendiente de documentar** (cuando existan): el .exe y su instalador (Fase C). La licencia MIT y el
nombre nuevo ya están documentados.

---

## 7. Decisiones tomadas

| # | Decisión | Consecuencia |
|---|---|---|
| 1 | **El .exe se reparte.** El repositorio, hoy privado, se hará público y cualquiera que lo encuentre deberá poder descargarlo y usarlo | Se aplican las fases A–D de la sección 5; hay que resolver la fuente y FFmpeg, y publicar en GitHub Releases |
| 2 | **Duración:** un vídeo de 89 s se sube entero; si no cabe, se parte en partes de **mínimo 45 s**. Depende del número de caracteres de la historia | Por defecto es 90/45/90, pero el usuario usa **70/45/70** en su `.env` (decidido el 22/11). Falta probar partes más largas en YouTube (P4) |
| 3 | **El programador tendrá las dos opciones:** ventana abierta y tarea de Windows | Ya existen las dos (`run_scheduler.py` y `instalar_tarea_programada.ps1`); la guía las documenta. Con el .exe, la tarea apuntará al ejecutable (C2) |
| 4 | **Por ahora solo publicación local** | `PUBLISH_PLATFORM=local` es el valor por defecto y P5 queda aparcado |
| 5 | **Documentación: opción A** | Hecho (sección 6) |
| 6 | **Conservar el motor antiguo (MoviePy)** durante la transición del render | `RENDER_ENGINE=moviepy\|ffmpeg` en P3c |
| 7 | **Licencia MIT** y **repositorio nuevo** `vertical-story-video-creator` (22/11) | MIT sustituyó la decisión inicial de GPL-3.0. Repo creado y subido (22/11); falta comprobar las licencias de los binarios y modelos antes del .exe |

### Abiertas

- ~~**¿Qué licencia tendrá el proyecto?**~~ **Resuelta: MIT**, que sustituyó la decisión inicial del
  22/11 por GPL-3.0. La licencia vigente ya está en `LICENSE`; antes de empaquetar, hay que cumplir las
  licencias de FFmpeg y del resto de dependencias.

## Orden sugerido

1. ~~Confirmar que se puede volver a generar tras cancelar (P2)~~ — hecho el 15/11.
2. Antes de hacer público el repositorio: ~~revisar y limpiar el historial~~ — hecho (revisado el 18/11 y
   PDF eliminados el 22/11); licencia vigente MIT (sustituyó la decisión inicial GPL-3.0) y decidido publicar en un **repositorio nuevo**
   (`vertical-story-video-creator`); creado y subido el 22/11 (commit `6d2a399`); documentación renombrada; falta hacerlo público (y borrar o dejar privado el repo antiguo).
3. P3a/P3b: implementados el 15/11 y con una primera medición el 16/11 (ver sección 1); queda ver tamaño y calidad (medir
   con `RENDER_PRESET`/`RENDER_CRF`); si sigue lento, P3c.
4. ~~P6 limpieza automática~~ — implementada y con tests en verde en Windows (18/11); se mueve a `usadas/`
   en lugar de borrar, con aviso en la GUI y botón para vaciar/marcar como subido.
5. Fase A del .exe (preparar el código), después B–D.
6. P5 (YouTube) cuando decidas publicar fuera de local.
7. Comercialización / licencias:
   - [x] La licencia del proyecto es MIT; sustituyó la decisión inicial GPL-3.0.
   - [x] `gui.py` ("Acerca de"), la guía y `THIRD_PARTY_NOTICES.md` reflejan la licencia vigente.
   - Comprobar la licencia de `ffmpeg.exe` y de las bibliotecas FFmpeg antes de incluirlas en el instalador/.exe.
   - Resolver PyAV (`av`) antes de un `.exe` cerrado: su código es BSD-3-Clause, pero la wheel incluye libx264
     y libx265 (GPL) y `faster-whisper` depende de ella.
   - Añadir EULA / términos de servicio y política de privacidad (edge-tts envía voz a Microsoft; YouTube API usa datos de Google).
   - Verificar marca/nombre "Vertical Story Video Creator" antes de publicar.
