"""
modules/cleanup.py
Archivo de lo usado (carpeta assets/usadas/) y borrado confirmado por el usuario.

El bot ya NO borra nada por su cuenta. Al terminar cada ciclo, `main.py` llama a
`archive_used_files`, que MUEVE a assets/usadas/ lo que ya no hace falta; la interfaz avisa de cuánto
ocupa y es el usuario quien decide borrarlo (`empty_used_folder`). Los vídeos finales solo pasan a
usadas cuando el usuario los marca como subidos (`mark_outputs_as_used`).

Es lógica por carpetas y sin dependencias del resto del proyecto, para poder probarla con carpetas
temporales. `main.py` la llama con el candado del pipeline tomado (así ningún otro ciclo está usando
esos archivos).

Qué se mueve al terminar un ciclo (solo los hijos directos de cada carpeta):
  - Audios (.mp3, .m4a, .wav) de assets/audio/  ->  usadas/audio/
  - Vídeos maestros huérfanos (`*_master.mp4`, de un render cancelado o fallido) de assets/output/ de
    más de 1 día  ->  usadas/maestros/. Se espera 1 día porque, si MoviePy no pudo renombrarlo, el
    maestro es el vídeo final.
  - Todo lo de assets/tmp/ (etiquetas de las partes, vídeos de prueba) de más de 1 día
    ->  usadas/temporales/

Qué NO se toca: historias, data/, gameplays, logs, enlaces simbólicos ni los vídeos finales (salvo
`mark_outputs_as_used`, que los lleva a usadas/videos/ cuando el usuario lo pide).
"""

import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger("reddit_bot")

DAY = 86400.0
MASTER_MIN_AGE_SECONDS = DAY     # un maestro más reciente podría ser el vídeo final de un ciclo
TEMP_MIN_AGE_SECONDS = DAY       # antigüedad a partir de la cual se archiva assets/tmp/
AUDIO_SUFFIXES = (".mp3", ".m4a", ".wav")
MASTER_SUFFIX = "_master.mp4"

USED_DIR_NAME = "usadas"
AUDIO_SUB = "audio"
MASTERS_SUB = "maestros"
TEMP_SUB = "temporales"
VIDEOS_SUB = "videos"
# Subcarpetas de usadas y cómo se llaman en los mensajes (en este orden)
USED_SUBFOLDERS = (
    (AUDIO_SUB, "audios"),
    (MASTERS_SUB, "vídeos maestros"),
    (TEMP_SUB, "temporales"),
    (VIDEOS_SUB, "vídeos subidos"),
)


@dataclass
class MoveReport:
    """Resultado de mover archivos a usadas: qué se movió, cuánto ocupaba y qué no se pudo mover."""

    moved: list = field(default_factory=list)       # rutas de destino
    moved_bytes: int = 0
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        if not self.moved:
            return "No había nada que mover a usadas."
        return f"{len(self.moved)} archivo(s) movido(s) a usadas ({human_size(self.moved_bytes)})."


@dataclass
class CleanupReport:
    """Resultado de vaciar usadas: qué se borró, cuánto espacio se liberó y qué no se pudo borrar."""

    deleted: list = field(default_factory=list)
    freed_bytes: int = 0
    errors: list = field(default_factory=list)

    def summary(self) -> str:
        if not self.deleted:
            return "No había nada que borrar."
        return f"{len(self.deleted)} archivo(s) borrado(s), {human_size(self.freed_bytes)} liberados."


@dataclass
class UsedSummary:
    """Número de archivos y tamaño total de una carpeta."""

    files: int = 0
    size: int = 0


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


def _unique_destination(folder: Path, name: str) -> Path:
    """Ruta libre dentro de `folder`: si `name` ya existe, añade _1, _2... antes de la extensión."""
    candidate = folder / name
    if not os.path.lexists(candidate):
        return candidate
    stem, suffix = os.path.splitext(name)
    counter = 1
    while True:
        candidate = folder / f"{stem}_{counter}{suffix}"
        if not os.path.lexists(candidate):
            return candidate
        counter += 1


def _move(path: Path, dest_folder: Path, reason: str, report: MoveReport) -> None:
    """Mueve `path` a `dest_folder` (sin pisar nada) y lo anota en `report`."""
    try:
        size = _tree_size(path)
        dest_folder.mkdir(parents=True, exist_ok=True)
        dest = _unique_destination(dest_folder, path.name)
        shutil.move(str(path), str(dest))
    except OSError as e:
        report.errors.append(f"{path.name}: {e}")
        return
    report.moved.append(dest)
    report.moved_bytes += size
    logger.info(f"📦 Movido '{path.name}' ({human_size(size)}) a {USED_DIR_NAME}/{dest_folder.name}: {reason}.")


def archive_used_files(
    audio_dir,
    output_dir,
    temp_dir,
    used_dir,
    now: float | None = None,
) -> MoveReport:
    """
    Mueve a `used_dir` los archivos que ya no hacen falta (ver el docstring del módulo) y devuelve un
    MoveReport. Un archivo que no se puede mover (por ejemplo, porque está abierto en otro programa)
    se anota en `report.errors` y no detiene el resto. No borra nada.
    """
    report = MoveReport()
    used_dir = Path(used_dir)
    now = time.time() if now is None else now

    def age_of(path: Path):
        try:
            return now - path.lstat().st_mtime
        except OSError:
            return None

    for path in _children(audio_dir):
        if path.is_file() and path.name.lower().endswith(AUDIO_SUFFIXES):
            _move(path, used_dir / AUDIO_SUB, "audio de un ciclo ya terminado", report)

    for path in _children(output_dir):
        age = age_of(path)
        if age is None or not path.is_file() or not path.name.lower().endswith(MASTER_SUFFIX):
            continue
        if age >= MASTER_MIN_AGE_SECONDS:
            _move(path, used_dir / MASTERS_SUB, "vídeo maestro huérfano", report)

    for path in _children(temp_dir):
        age = age_of(path)
        if age is not None and age >= TEMP_MIN_AGE_SECONDS:
            _move(path, used_dir / TEMP_SUB, "temporal de más de 1 día", report)

    return report


def list_final_videos(output_dir) -> list:
    """Vídeos finales (.mp4 que no son maestros) de `output_dir`, ordenados por nombre."""
    return sorted(
        (
            p for p in _children(output_dir)
            if p.is_file()
            and p.name.lower().endswith(".mp4")
            and not p.name.lower().endswith(MASTER_SUFFIX)
        ),
        key=lambda p: p.name.lower(),
    )


def mark_outputs_as_used(paths, output_dir, used_dir) -> MoveReport:
    """
    Mueve los vídeos finales indicados a used_dir/videos/ (el usuario los da por subidos). Solo acepta
    archivos .mp4 que estén directamente en `output_dir`: cualquier otro se anota como error.
    """
    report = MoveReport()
    output_dir = Path(output_dir)
    try:
        output_real = output_dir.resolve()
    except OSError:
        output_real = output_dir
    for raw in paths:
        path = Path(raw)
        try:
            inside = path.parent.resolve() == output_real
        except OSError:
            inside = False
        if (
            not inside
            or path.is_symlink()
            or not path.is_file()
            or not path.name.lower().endswith(".mp4")
        ):
            report.errors.append(f"{path.name}: no es un vídeo de {output_dir.name}/")
            continue
        _move(path, Path(used_dir) / VIDEOS_SUB, "vídeo marcado como subido", report)
    return report


def _folder_summary(folder: Path) -> UsedSummary:
    summary = UsedSummary()
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                summary.size += os.path.getsize(os.path.join(root, name))
            except OSError:
                continue
            summary.files += 1
    return summary


def used_summary(used_dir) -> UsedSummary:
    """Archivos y tamaño total de lo que hay en `used_dir` (0 si la carpeta no existe)."""
    return _folder_summary(Path(used_dir))


def used_breakdown(used_dir) -> list:
    """Lista de (nombre para mostrar, UsedSummary) por subcarpeta de usadas, solo las que tienen algo."""
    used_dir = Path(used_dir)
    result = []
    for sub, label in USED_SUBFOLDERS:
        summary = _folder_summary(used_dir / sub)
        if summary.files:
            result.append((label, summary))
    return result


def empty_used_folder(used_dir) -> CleanupReport:
    """
    Borra DEFINITIVAMENTE todo lo que hay dentro de `used_dir` (la carpeta en sí se conserva). Solo
    funciona con una carpeta llamada 'usadas', como protección frente a pasar otra ruta por error.
    Los enlaces simbólicos se quitan sin tocar su destino.
    """
    used_dir = Path(used_dir)
    if used_dir.name != USED_DIR_NAME:
        raise ValueError(f"Solo se puede vaciar una carpeta llamada '{USED_DIR_NAME}', no '{used_dir.name}'.")

    report = CleanupReport()
    if not used_dir.is_dir():
        return report

    for root, dirs, files in os.walk(used_dir, topdown=False):
        for name in files:
            path = Path(root) / name
            try:
                size = path.lstat().st_size
                path.unlink()
            except OSError as e:
                report.errors.append(f"{path.name}: {e}")
                continue
            report.deleted.append(path)
            report.freed_bytes += size
            logger.info(f"🗑️ Borrado '{path.name}' ({human_size(size)}) de {USED_DIR_NAME}/.")
        for name in dirs:
            path = Path(root) / name
            try:
                if path.is_symlink():
                    path.unlink()
                else:
                    path.rmdir()
            except OSError:
                pass  # carpeta con algo que no se pudo borrar: ya consta en report.errors
    return report
