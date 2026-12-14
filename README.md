# Vertical Story Video Creator

Convierte historias escritas en vídeos verticales (9:16, 1080×1920) estilo "Reddit Stories" para
TikTok, YouTube Shorts o Instagram Reels: narración con voz sintética, gameplay de fondo y
subtítulos palabra por palabra.

> El estilo se inspira en las "historias de Reddit", pero **no descarga nada de Reddit**: las historias son archivos `.txt` que tú
> colocas en `data/stories/`. La descarga automática solo se usa para conseguir vídeos de gameplay
> de los canales de YouTube que configures.

## Qué hace

- Narración con voz neuronal gratuita (`edge-tts`), sin claves de API.
- Subtítulos sincronizados palabra por palabra (Whisper).
- Gameplay de fondo con memoria: no repite nunca el mismo tramo.
- Si el vídeo dura 90 s o menos, lo deja entero; si dura más, lo divide en partes de 45 a 90 s
  cortadas al final de una frase y con "Parte X/Y" en pantalla.
- Interfaz gráfica, ejecución desde la terminal y programador automático (cada 8 h por defecto)
  con avisos si algo falla o se acaban las historias.
- Publicación local (por defecto) o subida a YouTube.
- Al terminar cada ciclo, archiva audios, maestros huérfanos y temporales en `assets/usadas/`; no borra
  nada automáticamente. La pestaña **Archivos** muestra el espacio usado, permite abrir esa carpeta y
  marcar varios vídeos finales como subidos; estos se mueven a `assets/usadas/videos/`.
- Si la GUI o el programador siguen abiertos, cada ciclo nuevo vuelve a leer el `.env` actual. Las
  variables del sistema que no proceden del archivo conservan prioridad.

## Estado

Funciona en **Windows** ejecutándolo desde el código fuente. Un ejecutable `.exe` con instalador
está planificado pero **todavía no existe**: consulta [ROADMAP.md](ROADMAP.md).

## Inicio rápido

Necesitas Python 3.10 o posterior y [FFmpeg](https://ffmpeg.org/) disponible en el `PATH`.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Pon una historia en `data/stories/` (un `.txt`: título, línea en blanco y cuerpo) y ejecuta:

```powershell
.\lanzar_gui.bat                          # interfaz gráfica
.\.venv\Scripts\python.exe run.py         # una ejecución desde la terminal
.\.venv\Scripts\python.exe run_scheduler.py   # programador automático
```

Por defecto los vídeos se dejan en `assets/output/` y no se sube nada a ninguna plataforma.

## Documentación

- [GUIA_DE_USO.md](GUIA_DE_USO.md): instalación completa, configuración, programador, YouTube y
  solución de problemas.
- [docs/DESARROLLO.md](docs/DESARROLLO.md): estructura del código, decisiones de diseño y tests.
- [ROADMAP.md](ROADMAP.md): estado del proyecto y próximos pasos.

## Avisos

- Usa solo vídeos de gameplay y textos que tengas derecho a utilizar. Publicar contenido de otras
  personas o repetitivo puede incumplir las políticas de cada plataforma.
- Este proyecto no está afiliado a Reddit, YouTube, TikTok ni Microsoft. `edge-tts` usa un servicio
  de Microsoft no oficial que puede cambiar o dejar de funcionar.

## Licencia

Copyright (C) 2026 Carlos Jiménez Martín

Este programa se distribuye bajo la licencia [MIT](LICENSE). Se distribuye sin ninguna garantía. Las
licencias del software de terceros que usa están resumidas en [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
