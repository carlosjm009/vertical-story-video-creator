"""
main.py
Orquestador del pipeline: historia -> gameplay -> voz -> fondo -> montaje -> publicación.

Código de salida: 0 si el pipeline terminó bien, 1 si falló en cualquier fase
(así run_scheduler.py y la GUI pueden saber de verdad si el ciclo salió bien) y 3
(EXIT_BUSY) si no se inició porque ya hay otra ejecución en curso: solo puede haber una a
la vez, venga de la GUI, de run.py o del programador (ver modules/pipeline_lock.py).
"""

import json
import logging
import os
import shutil
import sys
from datetime import datetime

from dotenv import load_dotenv

# La consola de Windows (o una tubería hacia la GUI) puede no ser UTF-8 y los
# mensajes llevan emojis y tildes: forzamos UTF-8 para que nunca falle al imprimir.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Parche de compatibilidad para versiones antiguas de MoviePy con Pillow nuevo
import PIL.Image
if not hasattr(PIL.Image, "ANTIALIAS"):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

from config import (
    ARCHIVE_USED_FILES,
    AUDIO_DIR,
    LOG_DIR,
    OUTPUT_DIR,
    PIPELINE_LOCK_FILE,
    PUBLISH_PLATFORM,
    STATUS_FILE,
    STORIES_DIR,
    TEMP_DIR,
    USED_DIR,
    USED_POSTS_FILE,
    VIDEO_TITLE_TEMPLATE,
    validate_backend_settings,
)

# --- Configuración de logging (antes de importar los módulos, que usan el mismo logger) ---
LOG_FILE = LOG_DIR / f"bot_{datetime.now().strftime('%Y%m%d')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("reddit_bot")

from modules.story_loader import get_next_story, mark_story_as_used
from modules.tts import text_to_speech
from modules.video_editor import create_final_video, get_next_background_segment, commit_background_progress
from modules.downloader import ensure_gameplay_exists
from modules.publisher import publish_video, fit_youtube_title, PublishResult
from modules.pipeline_lock import EXIT_BUSY, PipelineLock, describe_holder
from modules.cleanup import archive_used_files


def update_run_status(status: str, stage: str, message: str, progress: float | None = None) -> None:
    """Guarda el estado actual de ejecución para que la GUI y el usuario lo puedan consultar."""
    STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "status": status,
        "stage": stage,
        "message": message,
        "progress": progress,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    tmp_path = STATUS_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp_path, STATUS_FILE)


def save_used_post(post_id: str) -> None:
    """Anota el ID de la historia en data/used_posts.json (registro histórico)."""
    used_ids = set()
    if USED_POSTS_FILE.exists():
        try:
            data = json.loads(USED_POSTS_FILE.read_text(encoding="utf-8"))
            used_ids = set(data.get("used_ids", []))
        except Exception as e:
            logger.warning(f"No se pudo leer {USED_POSTS_FILE}: {e}. Se empieza de cero.")
    used_ids.add(post_id)
    USED_POSTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USED_POSTS_FILE.write_text(
        json.dumps({"used_ids": sorted(used_ids)}, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info(f"📝 Historia {post_id} anotada en el historial de usadas.")


def check_prerequisites() -> list[str]:
    """
    Comprueba que las herramientas externas necesarias estén disponibles.

    ffmpeg es obligatorio (Whisper lo usa para leer el audio). ImageMagick ya NO
    hace falta: con MoviePy 2.x el texto de los subtítulos se dibuja con Pillow.
    """
    missing = []
    if shutil.which("ffmpeg") is None:
        missing.append("ffmpeg")

    if missing:
        logger.error("Herramientas externas no encontradas:")
        for item in missing:
            logger.error(f"   - {item}")
        logger.error("Instala ffmpeg y añádelo al PATH antes de continuar.")
    return missing


def _video_title(story: dict, part: int, total: int) -> str:
    """Construye el título de publicación (plantilla + sufijo de parte, máx. 100 caracteres)."""
    story_title = story.get("title") or "Historia sin título"
    try:
        base = VIDEO_TITLE_TEMPLATE.format(title=story_title)
    except (KeyError, IndexError, ValueError):
        base = story_title
    suffix = f" (Parte {part}/{total})" if total > 1 else ""
    return fit_youtube_title(base, suffix)


def _fail(stage: str, message: str, progress: float) -> bool:
    update_run_status("failed", stage, message, progress)
    logger.error(f"❌ {message}")
    return False


def run_pipeline() -> bool:
    load_dotenv()
    update_run_status("running", "startup", "Iniciando pipeline...", 0.0)

    missing_tools = check_prerequisites()
    if missing_tools:
        return _fail("prerequisites", f"Faltan herramientas: {', '.join(missing_tools)}.", 0.0)

    config_errors = validate_backend_settings()
    if config_errors:
        return _fail("configuration", f"Configuración inválida: {' | '.join(config_errors)}", 0.0)

    logger.info("=" * 60)
    logger.info("🎬 BOT DE VÍDEOS DE HISTORIAS — Iniciando pipeline")
    logger.info("=" * 60)

    # --- FASE 1: historia local (primero, para no descargar gameplays si no hay nada que narrar) ---
    update_run_status("running", "loading_story", f"Buscando historia nueva en {STORIES_DIR}...", 0.1)
    logger.info(f"[1/5] Buscando historia nueva en {STORIES_DIR}...")
    try:
        story = get_next_story()
    except Exception as e:
        return _fail("loading_story", f"Error cargando historia: {e}", 0.1)

    if story is None:
        return _fail(
            "loading_story",
            f"No hay historias pendientes en {STORIES_DIR}. Añade un .txt (o restaura una usada "
            "desde la pestaña Historias o moviéndola de 'usadas' a esta carpeta).",
            0.1,
        )
    logger.info(f"✅ Historia encontrada: '{story.get('title')}' (archivo: {story['id']}.txt)")

    # --- FASE 2: gameplays disponibles ---
    update_run_status("running", "check_gameplays", "Verificando disponibilidad de vídeos de fondo...", 0.25)
    logger.info("[2/5] Verificando disponibilidad de vídeos de fondo...")
    if not ensure_gameplay_exists():
        return _fail(
            "check_gameplays",
            "No hay gameplays disponibles. Copia un vídeo en assets/gameplay o añade un canal en data/channels.txt.",
            0.25,
        )

    # --- FASE 3: texto a voz ---
    update_run_status("running", "tts", "Generando audio con edge-tts...", 0.45)
    logger.info("[3/5] Generando audio con edge-tts...")
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        audio_path = text_to_speech(
            title=story["title"],
            body=story["body"],
            output_filename=f"{story['id']}_{timestamp}.mp3",
            narrate_title=not story.get("title_generated", False),
        )
        logger.info(f"✅ Audio generado: {audio_path}")
    except Exception as e:
        return _fail("tts", f"Error generando audio: {e}", 0.45)

    # --- FASE 4: selección de fondo con memoria secuencial ---
    update_run_status("running", "background", "Consultando memoria de vídeo y calculando tramo...", 0.7)
    logger.info("[4/5] Consultando memoria de vídeo y calculando tramo...")
    try:
        try:
            background_clip_path, start_time, end_time = get_next_background_segment(audio_path)
        except RuntimeError as e:
            # Si el único gameplay estaba agotado, get_next_background_segment lo archiva;
            # en ese caso se intenta descargar otro y se reintenta una vez.
            logger.warning(f"⚠️ {e} Intentando conseguir un gameplay nuevo...")
            if not ensure_gameplay_exists():
                raise
            background_clip_path, start_time, end_time = get_next_background_segment(audio_path)
        logger.info(f"✅ Fondo seleccionado: {os.path.basename(background_clip_path)}")
    except Exception as e:
        return _fail("background", f"Error gestionando el fondo: {e}", 0.7)

    # --- FASE 5: montaje, subtítulos, fraccionamiento y publicación ---
    update_run_status("running", "render", "Iniciando montaje de vídeo y subtítulos (esto puede tardar)...", 0.85)
    logger.info("[5/5] Iniciando montaje de vídeo y subtítulos (esto puede tardar)...")
    try:
        rutas_generadas = create_final_video(
            audio_path=audio_path,
            background_clip_path=background_clip_path,
            start_time=start_time,
            end_time=end_time,
            story=story,
        )
    except Exception as e:
        logger.warning("⚠️ La historia NO se ha marcado como usada, así que se puede reintentar.")
        return _fail("render", f"Error crítico en el montaje del vídeo: {e}", 0.85)

    logger.info("✅ ¡Vídeo completado con éxito! Se han generado las siguientes partes:")
    for ruta in rutas_generadas:
        logger.info(f"   📁 {ruta}")

    # Solo ahora, con el vídeo ya generado, se confirma el tramo de gameplay consumido
    # (si el pipeline falla antes de llegar aquí, el tramo NO se pierde).
    try:
        commit_background_progress(background_clip_path, end_time)
    except Exception as e:
        logger.warning(f"⚠️ No se pudo guardar el progreso del gameplay: {e}")

    update_run_status("running", "publish", "Publicando los vídeos generados...", 0.95)
    logger.info(f"📤 Publicando los vídeos (plataforma: {PUBLISH_PLATFORM})...")
    results: list[PublishResult] = []
    total = len(rutas_generadas)
    for index, ruta in enumerate(rutas_generadas, start=1):
        try:
            result = publish_video(
                video_path=ruta,
                platform=PUBLISH_PLATFORM,
                title=_video_title(story, index, total),
            )
        except Exception as e:
            logger.error(f"❌ Error publicando '{ruta}': {e}")
            result = PublishResult(False, ruta)
        results.append(result)
        if result.success:
            logger.info(f"   ✅ Publicado: {result.target}")
        else:
            logger.error(f"   ❌ No se pudo publicar: {ruta}")

    # El vídeo ya existe en assets/output, así que la historia se da por consumida
    # aunque la publicación haya fallado (evita regenerarla gastando otro tramo de gameplay).
    try:
        mark_story_as_used(story["id"], story.get("title", story["id"]), story.get("source_file"))
        save_used_post(story["id"])
        logger.info(f"✅ Historia {story['id']} marcada como completada en el historial.")
    except OSError as e:
        return _fail(
            "finish",
            f"El vídeo se generó, pero no se pudo mover la historia a 'usadas' ({e}). "
            "Ciérrala si la tienes abierta en otro programa o se repetirá en la próxima ejecución.",
            1.0,
        )

    failed = [r for r in results if not r.success]
    if failed:
        return _fail(
            "publish",
            f"Vídeo generado en assets/output, pero falló la publicación de {len(failed)} de {total} "
            f"parte(s) en '{PUBLISH_PLATFORM}'. Revisa el log y data/published_videos.json.",
            1.0,
        )

    update_run_status("completed", "finish", "Vídeo generado correctamente.", 1.0)
    return True


def _run_guarded() -> bool:
    """Ejecuta el pipeline y garantiza que run_status.json nunca se queda en 'running'."""
    try:
        return run_pipeline()
    except KeyboardInterrupt:
        logger.warning("⏹️ Ejecución interrumpida por el usuario.")
        update_run_status("cancelled", "interrupted", "Ejecución interrumpida por el usuario.", None)
        return False
    except Exception as e:
        logger.exception("❌ Error inesperado en el pipeline")
        update_run_status("failed", "unexpected", f"Error inesperado: {e}", None)
        return False


def _run_cleanup() -> None:
    """
    Mueve a assets/usadas/ lo que ya no hace falta (ver modules/cleanup.py): no borra nada. Se llama con
    el candado del pipeline tomado y un fallo aquí nunca debe afectar al resultado del ciclo: solo se
    registra. La interfaz avisa después de cuánto ocupa usadas.
    """
    if not ARCHIVE_USED_FILES:
        return
    try:
        report = archive_used_files(AUDIO_DIR, OUTPUT_DIR, TEMP_DIR, USED_DIR)
    except Exception as e:
        logger.warning(f"⚠️ No se pudo archivar lo usado: {e}")
        return
    if report.moved:
        logger.info(f"📦 {report.summary()}")
    for error in report.errors:
        logger.warning(f"⚠️ Archivo de usados: no se pudo mover {error}")


def main() -> int:
    """
    Toma el candado del pipeline (solo puede haber una ejecución a la vez) y lo ejecuta.

    Devuelve el código de salida: 0 si salió bien, 1 si falló y EXIT_BUSY (3) si no se inició
    porque ya hay otra ejecución en curso. En ese último caso NO se toca run_status.json: pertenece
    a la ejecución que sí está en marcha.
    """
    lock = PipelineLock(PIPELINE_LOCK_FILE)
    try:
        acquired = lock.acquire()
    except OSError as e:
        # Un candado que no se puede crear no debe impedir trabajar: se avisa y se sigue sin él.
        logger.warning(f"⚠️ No se pudo crear el candado {PIPELINE_LOCK_FILE} ({e}). Se continúa sin él.")
        return 0 if _run_guarded() else 1

    if not acquired:
        logger.warning(
            f"⏸️ {describe_holder(PIPELINE_LOCK_FILE)} No se inicia otra ejecución: "
            "espera a que termine e inténtalo de nuevo."
        )
        return EXIT_BUSY

    try:
        succeeded = _run_guarded()
        _run_cleanup()  # con el candado tomado: ningún otro ciclo está usando assets/
        return 0 if succeeded else 1
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
