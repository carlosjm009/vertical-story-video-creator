"""
modules/story_loader.py

Fuente de historias local: en vez de conectarse a Reddit, el pipeline lee
historias que el propio usuario coloca como archivos .txt dentro de
STORIES_DIR (por defecto: data/stories/).

Formato esperado de cada archivo .txt:

    Título de la historia
    (línea en blanco, opcional)
    Resto del cuerpo de la historia, puede ocupar
    varias líneas y párrafos.

Si el archivo no tiene una línea en blanco separando título y cuerpo,
se asume que TODO el archivo es el cuerpo y se genera un título a partir
del nombre del archivo.

Estado de cada historia (la carpeta es la fuente de verdad):
  - Pendiente: el .txt está en STORIES_DIR. Se procesan por orden alfabético.
  - Usada: al terminar con éxito, el .txt se mueve a STORIES_DIR/usadas/ y se
    anota en data/story_history.json.

Para reutilizar una historia basta con dejar su .txt otra vez en STORIES_DIR
(a mano o con el botón "Mover a pendientes" de la GUI).
"""

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import STORIES_DIR, USED_STORIES_DIR, STORY_HISTORY_FILE

logger = logging.getLogger("reddit_bot")


def log_story_usage(story_id: str, title: str, source_file: Optional[Path | str] = None) -> None:
    """Guarda un registro de uso de la historia con fecha, título y origen."""
    STORY_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)

    history = []
    if STORY_HISTORY_FILE.exists():
        try:
            with open(STORY_HISTORY_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, list):
                history = loaded
        except Exception as e:
            logger.warning(f"⚠️ No se pudo leer {STORY_HISTORY_FILE}: {e}. Se empieza un historial nuevo.")

    history.append({
        "id": story_id,
        "title": title,
        "used_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(source_file) if source_file else None,
        "status": "used",
    })

    with open(STORY_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=4, ensure_ascii=False)


def mark_story_as_used(story_id: str, title: str, source_file: Optional[Path | str] = None) -> Optional[Path]:
    """
    Mueve el .txt de la historia a la carpeta de usadas y la anota en el historial.

    Si ya existía un archivo con el mismo nombre en 'usadas', NO se sobrescribe:
    el nuevo se guarda con una marca de fecha para no perder ninguna versión.

    Lanza OSError si no se puede mover el archivo (por ejemplo, si está abierto
    en otro programa), para que el llamador lo vea en lugar de repetir la
    historia sin avisar.

    Returns:
        Ruta final del archivo en 'usadas', o None si el original ya no existía.
    """
    USED_STORIES_DIR.mkdir(parents=True, exist_ok=True)

    source_path = Path(source_file) if source_file else STORIES_DIR / f"{story_id}.txt"
    destination_path = None

    if not source_path.exists():
        logger.warning(f"⚠️ No se encontró el archivo de historia {source_path} para moverlo a usadas.")
    else:
        destination_path = USED_STORIES_DIR / source_path.name
        if destination_path.exists():
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            destination_path = USED_STORIES_DIR / f"{source_path.stem}_{stamp}{source_path.suffix}"
        shutil.move(str(source_path), str(destination_path))
        logger.info(f"📦 Historia movida a usadas: {destination_path}")

    log_story_usage(story_id, title, source_path)
    return destination_path


def _read_text(path: Path) -> str:
    """Lee un .txt como UTF-8 (con o sin BOM); si no es UTF-8 prueba con Windows-1252."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        logger.warning(f"⚠️ '{path.name}' no está en UTF-8; se lee como Windows-1252. Guárdalo en UTF-8 para evitar problemas.")
        return path.read_text(encoding="cp1252", errors="replace")


def _parse_story_file(path: Path) -> dict:
    """Divide el contenido de un .txt en título + cuerpo."""
    raw = _read_text(path).strip()
    lines = raw.splitlines()

    if not lines:
        raise ValueError("el archivo está vacío")

    titulo = lines[0].strip()
    resto = lines[1:]

    # Si la línea siguiente al título está en blanco, es el separador título/cuerpo
    if resto and resto[0].strip() == "":
        resto = resto[1:]

    cuerpo = "\n".join(resto).strip()

    if not cuerpo:
        # No había cuerpo aparte: todo el archivo es el cuerpo y el título se
        # genera a partir del nombre del archivo ("historia_01.txt" -> "Historia 01").
        cuerpo = titulo
        titulo = path.stem.replace("_", " ").replace("-", " ").strip().capitalize()

    return {"title": titulo, "body": cuerpo}


def get_next_story() -> Optional[dict]:
    """
    Busca en STORIES_DIR el primer archivo .txt (por orden alfabético).

    Returns:
        Dict con la historia lista para el resto del pipeline
        (id, title, body, texto_completo, length, source_file), o None si no
        hay ningún .txt utilizable en la carpeta.
    """
    STORIES_DIR.mkdir(parents=True, exist_ok=True)

    archivos = sorted(STORIES_DIR.glob("*.txt"), key=lambda p: p.name.lower())

    if not archivos:
        logger.warning(
            f"⚠️ No hay ningún archivo .txt en {STORIES_DIR}. "
            "Añade ahí tus historias (una por archivo) para que el bot pueda usarlas."
        )
        return None

    for archivo in archivos:
        try:
            parsed = _parse_story_file(archivo)
        except Exception as e:
            logger.warning(f"⚠️ No se pudo leer '{archivo.name}': {e}. Se ignora y se prueba con el siguiente.")
            continue

        titulo = parsed["title"]
        cuerpo = parsed["body"]
        texto_completo = f"{titulo}. {cuerpo}"

        return {
            "id": archivo.stem,
            "title": titulo,
            "body": cuerpo,
            "texto_completo": texto_completo,
            "length": len(texto_completo),
            "source_file": str(archivo),
        }

    logger.warning(f"⚠️ Ningún .txt de {STORIES_DIR} se pudo leer correctamente.")
    return None
