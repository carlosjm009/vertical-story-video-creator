"""
modules/video_editor.py
Módulos 3 y 4: selección del tramo de gameplay (con memoria secuencial) y
montaje del vídeo final con subtítulos karaoke (Whisper + MoviePy).
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile
import uuid  # Identificadores únicos para archivos temporales

from moviepy import AudioFileClip, CompositeVideoClip, TextClip, VideoFileClip, vfx
from moviepy.config import FFMPEG_BINARY
from PIL import ImageFont

from config import (
    AUDIO_DIR,
    GAMEPLAY_DIR,
    OUTPUT_DIR,
    PART_MAX_SECONDS,
    PART_MIN_SECONDS,
    PROGRESS_FILE,
    RENDER_CRF,
    RENDER_PRESET,
    SHOW_PART_LABEL,
    SHOW_PART_TITLE,
    SINGLE_VIDEO_MAX_SECONDS,
    TEMP_DIR,
    USED_GAMEPLAY_DIR,
    list_gameplay_files,
)
from modules.splitting import compute_split_ranges, part_label, part_title_lines, sentence_end_times
from modules.transcriber import transcribe_words

logger = logging.getLogger("reddit_bot")

# --- Resolución de fuente para los subtítulos ---
# MoviePy 2.x necesita la ruta a un archivo de fuente (.ttf/.otf) real, no
# un nombre de familia como "Impact". Se prueban rutas típicas de Windows; si
# no hay ninguna, TextClip usará su fuente por defecto en vez de fallar.
_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\Impact.ttf",
    r"C:\Windows\Fonts\Arialbd.ttf",
]


def _resolve_subtitle_font():
    for candidate in _FONT_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    logger.warning(
        "No se encontró ninguna fuente TTF para los subtítulos (se probaron: %s). "
        "Se usará la fuente por defecto de MoviePy.",
        ", ".join(_FONT_CANDIDATES),
    )
    return None


SUBTITLE_FONT = _resolve_subtitle_font()

# Tamaño de fuente y grosor de contorno de los subtítulos karaoke. Se definen
# aquí porque también los necesita _resolve_subtitle_box_height().
SUBTITLE_FONT_SIZE = 110
SUBTITLE_STROKE_WIDTH = 5.5

# Fotogramas por segundo del vídeo final (los gameplays suelen ser de 60 fps).
# Más fps = render mucho más lento, pero movimiento más fluido. 30 es el estándar
# de TikTok/Shorts. El fondo se fija a estos fps desde el principio.
OUTPUT_FPS = 30


def _resolve_subtitle_box_height(font_path, font_size, stroke_width, extra_padding=12):
    """
    Calcula una altura FIJA (en px) para la caja de cada palabra del subtítulo,
    en vez de dejar que MoviePy la auto-calcule palabra por palabra.

    Motivo (bug real de MoviePy 2.x + Pillow >= 10): con altura None, MoviePy
    ajusta la caja al bounding box exacto de cada palabra, pero coloca el texto
    usando el ascenso GENÉRICO de la fuente. Las palabras sin mayúsculas ni
    tildes se dibujan más abajo de lo previsto y las letras con descendente
    (p, y, q, g, j) quedan recortadas. Con una altura fija (ascenso + descenso)
    el hueco bajo la línea base es siempre suficiente.
    """
    try:
        pil_font = (
            ImageFont.truetype(font_path, font_size)
            if font_path
            else ImageFont.load_default(font_size)
        )
        ascent, descent = pil_font.getmetrics()
    except Exception as e:
        logger.warning(
            f"⚠️ No se pudieron leer las métricas de la fuente de subtítulos ({e}). "
            "Se usará una altura de caja de seguridad."
        )
        ascent, descent = int(font_size * 0.9), int(font_size * 0.3)

    return ascent + descent + int(stroke_width * 2) + extra_padding


SUBTITLE_BOX_HEIGHT = _resolve_subtitle_box_height(
    SUBTITLE_FONT, SUBTITLE_FONT_SIZE, SUBTITLE_STROKE_WIDTH
)


# ============================================================
#  Fraccionamiento del vídeo final
# ============================================================

# Posición y estilo de la etiqueta "Parte X/Y" (parte superior, fuera de los subtítulos del centro)
PART_LABEL_FONT_SIZE = 64
PART_LABEL_Y = 230
# Si la etiqueta lleva el título de la historia, este va en líneas centradas algo más pequeñas
# encima de "Parte X/Y". ffmpeg no centra texto de varias líneas, así que cada línea es un filtro.
PART_LABEL_TITLE_FONT_SIZE = 54
PART_LABEL_TITLE_LINE_STEP = 66


def _filter_path(path) -> str:
    """Ruta lista para una opción de filtro de ffmpeg: usa "/" y escapa los ":" (unidad de disco)."""
    return str(path).replace("\\", "/").replace(":", "\\:")


def _part_label_filter(title_lines, part_text, tmp_dir):
    """
    Filtros `drawtext` de ffmpeg que escriben arriba del vídeo el título de la historia
    (`title_lines`, una línea centrada cada una) y debajo `part_text` ("Parte X/Y"), o None si no hay
    ninguna fuente TTF disponible (sin ella, drawtext puede fallar en Windows).

    Los textos se pasan con `textfile` (archivos UTF-8 dentro de `tmp_dir`) y `expansion=none`, para
    que comillas, dos puntos, porcentajes o tildes del título no rompan el filtro.
    """
    if not SUBTITLE_FONT:
        return None
    # En los filtros de ffmpeg la ruta usa "/" y los ":" (unidad de disco) van escapados
    font = SUBTITLE_FONT.replace("\\", "/").replace(":", "\\:")
    entries = [(line, PART_LABEL_TITLE_FONT_SIZE) for line in title_lines] + [(part_text, PART_LABEL_FONT_SIZE)]
    filters = []
    y = PART_LABEL_Y
    for index, (text, size) in enumerate(entries):
        text_file = os.path.join(tmp_dir, f"label_{index}.txt")
        with open(text_file, "w", encoding="utf-8") as handle:
            handle.write(text)
        filters.append(
            f"drawtext=fontfile='{font}':textfile='{_filter_path(text_file)}':expansion=none:"
            f"fontsize={size}:fontcolor=white:borderw=4:bordercolor=black:x=(w-text_w)/2:y={y}"
        )
        y += PART_LABEL_TITLE_LINE_STEP
    return ",".join(filters)


def _build_part_command(input_path: str, start: float, duration: float, part_path: str, video_filter=None) -> list:
    # -ss ANTES de -i = búsqueda rápida; -t = duración exacta del segmento.
    cmd = [
        FFMPEG_BINARY, "-y",
        "-ss", f"{start:.3f}",
        "-i", input_path,
        "-t", f"{duration:.3f}",
    ]
    if video_filter:
        cmd += ["-vf", video_filter]
    cmd += [
        "-c:v", "libx264", "-preset", RENDER_PRESET, "-crf", str(RENDER_CRF),
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        part_path,
    ]
    return cmd


def _run_ffmpeg(cmd: list) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def split_video_into_parts(
    input_path: str,
    sentence_ends=(),
    show_label: bool = SHOW_PART_LABEL,
    single_max: float = SINGLE_VIDEO_MAX_SECONDS,
    part_min: float = PART_MIN_SECONDS,
    part_max: float = PART_MAX_SECONDS,
    title: str | None = None,
    show_title: bool = SHOW_PART_TITLE,
) -> list:
    """
    Decide si el vídeo se sube entero o se divide en partes (ver compute_split_ranges):
    hasta `single_max` segundos se devuelve tal cual; si dura más, se divide en partes
    de entre `part_min` y `part_max` segundos.

    Los cortes se hacen al final de una frase (`sentence_ends`, en segundos) siempre
    que sea posible. Cada parte lleva escrito "Parte X/Y" arriba si `show_label` es True,
    y encima el `title` de la historia (centrado y en varias líneas si hace falta) si `show_title`
    también lo es.

    Se usa ffmpeg directamente (en lugar de MoviePy) para evitar el bug de
    MoviePy que pierde el proceso interno de ffmpeg al escribir varios
    subclips del mismo clip padre en bucle ('NoneType' object has no
    attribute 'stdout').
    """
    with VideoFileClip(input_path) as video:
        total_duration = video.duration

    ranges = compute_split_ranges(
        total_duration,
        sentence_ends,
        single_max=single_max,
        part_min=part_min,
        part_max=part_max,
    )

    # Si el vídeo no supera el límite para subirlo entero, no hace falta trocearlo
    if len(ranges) == 1:
        return [input_path]

    base_dir = os.path.dirname(input_path)
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    for suffix in ("_master", "_final"):
        if base_name.endswith(suffix):
            base_name = base_name[: -len(suffix)]

    total_parts = len(ranges)
    logger.info(
        f"✂️ La historia dura {total_duration:.1f}s. Fraccionando en {total_parts} partes "
        f"(cortes al final de frase cuando es posible)..."
    )

    title_lines = part_title_lines(title) if (show_label and show_title and title) else []
    parts_paths = []
    for part_num, (start, end) in enumerate(ranges, start=1):
        part_duration = end - start
        part_path = os.path.join(base_dir, f"{base_name}_part{part_num}.mp4")

        logger.info(f"   🔹 Generando parte {part_num}/{total_parts} ({start:.1f}s a {end:.1f}s)...")

        part_text = part_label(part_num, total_parts)
        # De más a menos completa: título + "Parte X/Y", solo "Parte X/Y" y, al final, sin etiqueta
        label_options = []
        if show_label:
            if title_lines:
                label_options.append(("el título y 'Parte X/Y'", title_lines))
            label_options.append(("'Parte X/Y'", []))

        result = None
        with tempfile.TemporaryDirectory(prefix="label_", dir=TEMP_DIR) as tmp_dir:
            for description, lines in label_options:
                video_filter = _part_label_filter(lines, part_text, tmp_dir)
                if video_filter is None:  # sin fuente TTF no hay etiqueta posible
                    break
                result = _run_ffmpeg(_build_part_command(input_path, start, part_duration, part_path, video_filter))
                if result.returncode == 0:
                    break
                # Algunas compilaciones de ffmpeg no incluyen drawtext: no se pierde la parte por eso
                logger.warning(f"⚠️ ffmpeg no pudo escribir {description} en la parte {part_num}/{total_parts}.")

        if result is None or result.returncode != 0:
            if result is not None:
                logger.warning(f"⚠️ Se genera la parte {part_num}/{total_parts} sin etiqueta.")
            result = _run_ffmpeg(_build_part_command(input_path, start, part_duration, part_path, None))

        if result.returncode != 0:
            stderr_tail = result.stderr.strip()[-2000:]
            raise RuntimeError(
                f"ffmpeg no pudo generar la parte {part_num} "
                f"({start:.1f}s a {end:.1f}s):\n{stderr_tail}"
            )

        parts_paths.append(part_path)

    return parts_paths


# ============================================================
#  Selección del fondo con memoria secuencial
# ============================================================

def _load_progress() -> dict:
    if PROGRESS_FILE.exists():
        try:
            data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception as e:
            logger.warning(f"⚠️ No se pudo leer {PROGRESS_FILE}: {e}. Se empieza de cero.")
    return {}


def _archive_exhausted_video(video_path) -> None:
    """
    Mueve un vídeo de gameplay ya agotado (sin tramos libres) a used_gameplays/,
    para que ensure_gameplay_exists() detecte que hace falta descargar contenido nuevo.
    """
    try:
        USED_GAMEPLAY_DIR.mkdir(parents=True, exist_ok=True)
        destination = USED_GAMEPLAY_DIR / video_path.name
        if destination.exists():
            destination = USED_GAMEPLAY_DIR / f"{video_path.stem}_{uuid.uuid4().hex[:8]}{video_path.suffix}"
        shutil.move(str(video_path), str(destination))
        logger.info(f"   '{video_path.name}' archivado en {USED_GAMEPLAY_DIR.name}/ (agotado, sin tramos libres).")
    except OSError as e:
        logger.warning(f"⚠️ No se pudo archivar el vídeo agotado '{video_path.name}': {e}")


def commit_background_progress(video_path: str, end_time: float) -> None:
    """
    Confirma en disco el nuevo punto de memoria secuencial de un vídeo de fondo.
    IMPORTANTE: solo se debe llamar cuando el vídeo final se ha generado con
    éxito; si se guardara al elegir el tramo, una ejecución que falla más
    adelante "quemaría" ese tramo sin haber producido ningún vídeo.
    """
    progress = _load_progress()
    video_name = os.path.basename(video_path)
    progress[video_name] = end_time
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROGRESS_FILE.write_text(json.dumps(progress, indent=4, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Progreso de '{video_name}' confirmado en memoria: hasta {end_time:.1f}s")


def get_next_background_segment(audio_path: str):
    """
    Selecciona el siguiente tramo disponible de un vídeo de gameplay usando la
    memoria secuencial de data/video_progress.json.

    Se prefiere el primer vídeo (por nombre) al que le quede metraje suficiente
    para cubrir todo el audio. Si ninguno lo tiene, se usa el que más metraje
    conserve (el fondo se repetirá en bucle el resto de la narración).

    Devuelve una tupla (ruta_del_vídeo, start_time, end_time).
    """
    progress = _load_progress()

    with AudioFileClip(audio_path) as audio:
        needed_duration = audio.duration

    if not needed_duration or needed_duration <= 0:
        raise ValueError(f"El audio '{audio_path}' no tiene duración válida ({needed_duration}).")

    candidates = []  # (ruta, segundo_donde_se_quedó, duración_total)
    chosen = None
    for video_path in list_gameplay_files():
        current_progress = float(progress.get(video_path.name, 0.0))

        try:
            with VideoFileClip(str(video_path)) as video:
                video_duration = video.duration
        except Exception as e:
            logger.warning(f"⚠️ No se pudo leer '{video_path.name}' ({e}). Se ignora este vídeo.")
            continue

        # Vídeo agotado: archivarlo y probar con el siguiente
        if current_progress >= video_duration - 1:
            logger.info(f"   ➡️ '{video_path.name}' ya está completamente usado. Probando siguiente...")
            _archive_exhausted_video(video_path)
            continue

        candidates.append((video_path, current_progress, video_duration))
        if video_duration - current_progress >= needed_duration:
            chosen = candidates[-1]
            break

    if chosen is None and candidates:
        chosen = max(candidates, key=lambda c: c[2] - c[1])

    if chosen is None:
        raise RuntimeError(
            f"No hay ningún gameplay con tramos sin usar en {GAMEPLAY_DIR}. "
            "Añade más vídeos o restablece data/video_progress.json."
        )

    video_path, start_time, video_duration = chosen
    end_time = min(start_time + needed_duration, video_duration)

    # NOTA: la memoria NO se guarda aquí, sino en commit_background_progress()
    # cuando el vídeo final se ha generado con éxito (ver main.py).
    logger.info(f"   🎬 Tramo seleccionado: '{video_path.name}' [{start_time:.1f}s → {end_time:.1f}s]")
    return str(video_path), start_time, end_time


# ============================================================
#  Montaje final
# ============================================================

def _safe_close(*clips) -> None:
    for clip in clips:
        if clip is not None:
            try:
                clip.close()
            except Exception:
                pass


def create_final_video(audio_path: str, background_clip_path: str, start_time: float, end_time: float, story: dict = None) -> list:
    """
    Monta el vídeo final con el tramo elegido por la memoria, subtítulos
    sincronizados palabra a palabra, lo renderiza y lo fracciona si dura más
    de SINGLE_VIDEO_MAX_SECONDS (cortando al final de una frase). Devuelve la lista de
    archivos generados.
    """
    audio = None
    source_clip = None
    bg_clip = None
    final_video = None
    unique_temp_audio = str(AUDIO_DIR / f"temp_audio_{uuid.uuid4().hex}.m4a")
    retry_temp_audio = str(AUDIO_DIR / f"temp_audio_retry_{uuid.uuid4().hex}.m4a")

    story_id = story.get("id", "output") if story else "output"
    master_path = str(OUTPUT_DIR / f"{story_id}_master.mp4")

    try:
        # 1. Audio y transcripción (palabra a palabra: vital para el estilo "karaoke")
        logger.info("   [4.1] Transcribiendo audio...")
        audio = AudioFileClip(audio_path)
        words = transcribe_words(audio_path, language="es")
        # Instantes en que acaba cada frase: se usan para cortar el vídeo sin partir frases
        sentence_ends = sentence_end_times(words, total_duration=audio.duration)

        # 2. Fondo: tramo exacto que dicta la memoria
        logger.info("   [4.2] Preparando y reencuadrando vídeo de fondo (9:16)...")
        source_clip = VideoFileClip(background_clip_path)
        bg_clip = source_clip.subclipped(start_time, end_time).with_fps(OUTPUT_FPS)

        # Si el tramo es más corto que el audio (el gameplay se queda sin metraje),
        # se repite en bucle para que nunca falte imagen durante la narración.
        if bg_clip.duration < audio.duration:
            logger.warning(
                f"   ⚠️ El tramo de fondo dura {bg_clip.duration:.1f}s pero el audio "
                f"dura {audio.duration:.1f}s. Repitiendo el fondo en bucle."
            )
            bg_clip = bg_clip.with_effects([vfx.Loop(duration=audio.duration)])
        elif bg_clip.duration > audio.duration:
            bg_clip = bg_clip.subclipped(0, audio.duration)

        # Recorte centrado a 9:16 (vertical)
        w, h = bg_clip.size
        target_ratio = 9 / 16
        if w / h > target_ratio:
            new_w = int(h * target_ratio)
            bg_clip = bg_clip.cropped(x1=(w - new_w) / 2, x2=(w + new_w) / 2, y1=0, y2=h)
        else:
            new_h = int(w / target_ratio)
            bg_clip = bg_clip.cropped(x1=0, x2=w, y1=(h - new_h) / 2, y2=(h + new_h) / 2)

        # Escalado a 1080x1920 exactos (estándar de TikTok/Shorts)
        bg_clip = bg_clip.resized(new_size=(1080, 1920))
        bg_clip = bg_clip.with_audio(audio)

        # 3. Subtítulos (una palabra cada vez, estilo Impact amarillo)
        logger.info("   [4.3] Generando subtítulos sincronizados...")
        text_clips = []
        for word_info in words:
            word_text = str(word_info.get("word", "")).strip()
            start = word_info.get("start")
            end = word_info.get("end")

            if not word_text or start is None or end is None or start >= audio.duration:
                continue
            # Duración mínima y sin pasarse del final del audio
            end = min(max(end, start + 0.05), audio.duration)

            txt_clip_kwargs = dict(
                text=word_text,
                font_size=SUBTITLE_FONT_SIZE,
                color="yellow",
                stroke_color="black",
                stroke_width=SUBTITLE_STROKE_WIDTH,
                method="caption",
                size=(900, SUBTITLE_BOX_HEIGHT),
                margin=(20, 20),
                text_align="center",
                vertical_align="top",
            )
            if SUBTITLE_FONT:
                txt_clip_kwargs["font"] = SUBTITLE_FONT

            txt_clip = (
                TextClip(**txt_clip_kwargs)
                .with_start(start)
                .with_end(end)
                .with_position(("center", "center"))
            )
            text_clips.append(txt_clip)

        if not text_clips:
            logger.warning("   ⚠️ La transcripción no devolvió ninguna palabra: el vídeo saldrá SIN subtítulos.")

        # 4. Composición y render del vídeo maestro
        logger.info(f"   [4.4] Renderizando vídeo maestro (x264 {RENDER_PRESET}, CRF {RENDER_CRF})...")
        final_video = CompositeVideoClip([bg_clip] + text_clips)

        try:
            final_video.write_videofile(
                master_path,
                fps=OUTPUT_FPS,
                codec="libx264",
                audio_codec="aac",
                temp_audiofile=unique_temp_audio,
                remove_temp=True,
                logger=None,
                threads=4,
                preset=RENDER_PRESET,
                ffmpeg_params=["-crf", str(RENDER_CRF)],  # Menor número = mejor calidad y archivo más grande
            )
        except Exception as e:
            logger.warning(f"⚠️ Fallo al renderizar con el encoder habitual: {e}. Reintentando con mpeg4...")
            try:
                final_video.write_videofile(
                    master_path,
                    fps=OUTPUT_FPS,
                    codec="mpeg4",
                    audio_codec="aac",
                    temp_audiofile=retry_temp_audio,
                    remove_temp=True,
                    logger=None,
                )
            except Exception as retry_e:
                raise RuntimeError(f"Error crítico en el reintento del renderizado: {retry_e}") from e
    finally:
        # Liberar recursos y borrar temporales huérfanos pase lo que pase
        _safe_close(final_video, bg_clip, source_clip, audio)
        for temp_file in (unique_temp_audio, retry_temp_audio):
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except OSError:
                    pass

    # 5. Fraccionar el vídeo maestro si supera el límite para subirlo entero
    final_parts = split_video_into_parts(
        master_path,
        sentence_ends=sentence_ends,
        show_label=SHOW_PART_LABEL,
        title=story.get("title") if story else None,
    )

    if len(final_parts) > 1:
        # Se conservan solo las partes; el maestro pesado sobra
        if os.path.exists(master_path):
            os.remove(master_path)
    else:
        # Un solo vídeo: renombrar "<id>_master.mp4" a "<id>.mp4"
        single_path = str(OUTPUT_DIR / f"{story_id}.mp4")
        try:
            os.replace(master_path, single_path)
            final_parts = [single_path]
        except OSError as e:
            logger.warning(f"⚠️ No se pudo renombrar el vídeo maestro ({e}); se conserva '{master_path}'.")

    return final_parts
