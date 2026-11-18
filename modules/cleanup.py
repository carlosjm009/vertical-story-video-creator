"""
modules/cleanup.py
Limpieza de los archivos que se acumulan en assets/ (P6 del ROADMAP).

Es lógica por carpetas y sin dependencias del resto del proyecto, para poder probarla con carpetas
temporales. `main.py` la llama al terminar cada ciclo, con el candado del pipeline tomado (así
ningún otro ciclo está usando esos archivos).

Qué borra (siempre por fecha de modificación y solo los hijos directos de cada carpeta):
  - Audios (.mp3, .m4a, .wav) de assets/audio/ de más de `days` días. Además, los que están vacíos
    (0 bytes: un ciclo cancelado mientras se generaba la voz) y los temporales de MoviePy
    (`temp_audio*`), a partir de 1 hora.
  - Vídeos maestros huérfanos (`*_master.mp4`, de un render cancelado o fallido) de más de `days`
    días. Se espera `days` porque, si MoviePy no pudo renombrarlo, el maestro es el vídeo final.
  - Los vídeos finales de assets/output/ de más de `output_days` días, solo si `output_days` > 0.
    Por defecto NO se borran: con la publicación local son el resultado del trabajo.
  - Todo lo de assets/tmp/ (etiquetas de las partes, vídeos de prueba) de más de 1 día.

No toca historias, data/, gameplays ni logs, ni sigue enlaces simbólicos. Con `days` <= 0 la
limpieza está desactivada (también la de `output_days`).
"""

import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger("reddit_bot")

DAY = 86400.0
MIN_AGE_SECONDS = 3600.0        # lo más reciente puede estar en uso: audios vacíos o temporales
TEMP_MAX_AGE_SECONDS = DAY      # antigüedad a partir de la cual se vacía assets/tmp/
AUDIO_SUFFIXES = (".mp3", ".m4a", ".wav")
MASTER_SUFFIX = "_master.mp4"


@dataclass
class CleanupReport:
    """Resultado de una limpieza: qué se borró, cuánto espacio se liberó y qué no se pudo borrar."""

    deleted: list = field(default_factory=list)
    freed_bytes: int = 0
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        if not self.deleted:
            return "Limpieza: no había nada que borrar."
        return (
            f"Limpieza: {len(self.deleted)} archivo(s) borrado(s), "
            f"{human_size(self.freed_bytes)} liberados."
        )


def human_size(size: float) -> str:
    """4096 -> '4.0 KB'."""
    if size < 1024:
        return f"{size:.0f} B"
    for unit in ("KB", "MB"):
        size /= 1024
        if size < 1024:
            return f"{size:.1f} {unit}"
    return f"{size / 1024:.1f} GB"


def _children(directory) -> list:
    """Hijos directos de `directory` que no son enlaces simbólicos (vacío si no existe)."""
    try:
        return sorted(p for p in Path(directory).iterdir() if not p.is_symlink())
    except OSError:
        return []


def _tree_size(path: Path) -> int:
    if not path.is_dir():
        return path.stat().st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def _delete(path: Path, reason: str, report: CleanupReport) -> None:
    try:
        size = _tree_size(path)
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    except OSError as e:
        report.errors.append(f"{path.name}: {e}")
        return
    report.deleted.append(path)
    report.freed_bytes += size
    logger.info(f"🧹 Borrado '{path.name}' ({human_size(size)}): {reason}.")


def cleanup_old_files(
    audio_dir,
    output_dir,
    temp_dir,
    days: int,
    output_days: int = 0,
    now: float | None = None,
) -> CleanupReport:
    """
    Borra los archivos viejos de `audio_dir`, `output_dir` y `temp_dir` (ver el docstring del
    módulo) y devuelve un CleanupReport. Un archivo que no se puede borrar (por ejemplo, porque
    está abierto en otro programa) se anota en `report.errors` y no detiene el resto.
    """
    report = CleanupReport()
    if days <= 0:
        return report

    now = time.time() if now is None else now
    max_age = days * DAY

    def age_of(path: Path):
        try:
            return now - path.lstat().st_mtime
        except OSError:
            return None

    for path in _children(audio_dir):
        name = path.name.lower()
        age = age_of(path)
        if age is None or not path.is_file() or not name.endswith(AUDIO_SUFFIXES):
            continue
        if age >= max_age:
            _delete(path, f"audio de más de {days} días", report)
        elif age >= MIN_AGE_SECONDS:
            if path.stat().st_size == 0:
                _delete(path, "audio vacío de un ciclo cancelado", report)
            elif name.startswith("temp_audio"):
                _delete(path, "audio temporal huérfano", report)

    for path in _children(output_dir):
        name = path.name.lower()
        age = age_of(path)
        if age is None or not path.is_file() or not name.endswith(".mp4"):
            continue
        if name.endswith(MASTER_SUFFIX):
            if age >= max_age:
                _delete(path, f"vídeo maestro huérfano de más de {days} días", report)
        elif output_days > 0 and age >= output_days * DAY:
            _delete(path, f"vídeo final de más de {output_days} días", report)

    for path in _children(temp_dir):
        age = age_of(path)
        if age is not None and age >= TEMP_MAX_AGE_SECONDS:
            _delete(path, "temporal de más de 1 día", report)

    return report
