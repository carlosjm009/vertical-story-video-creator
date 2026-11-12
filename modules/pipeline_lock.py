"""
modules/pipeline_lock.py
Candado del pipeline: garantiza que solo haya UNA ejecución a la vez, la lance quien la lance
(interfaz gráfica, run.py, main.py o el programador).

Usa un bloqueo del sistema operativo sobre un archivo (data/pipeline.lock):
  - Windows: msvcrt.locking sobre el primer byte del archivo.
  - Otros sistemas: fcntl.flock.

Como no depende de fechas ni de borrar archivos, el sistema operativo lo libera solo cuando el
proceso termina, incluso si se mata a la fuerza (cancelar desde la interfaz, límite de tiempo del
programador, apagar el PC...). No existen bloqueos "huérfanos" que haya que borrar a mano.

El byte 0 del archivo es el que se bloquea. A partir del byte 1 se guarda, solo a título
informativo, quién tiene el candado (PID y hora de inicio) para poder decírselo al usuario.

Módulo "puro": no importa config ni dependencias pesadas, así que es fácil de probar.
"""

import json
import os
from datetime import datetime
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

# Código de salida de main.py cuando no arranca porque ya hay otra ejecución en curso.
# Es distinto de 1 (fallo) para que el programador y la interfaz no lo traten como un error.
EXIT_BUSY = 3

_INFO_OFFSET = 1  # el byte 0 es el que se bloquea; la información del dueño va a continuación


class PipelineBusyError(RuntimeError):
    """Ya hay otra ejecución del pipeline en curso."""


def _ensure_lock_byte(f) -> None:
    """Se asegura de que el archivo tiene al menos el byte que se va a bloquear."""
    try:
        if f.seek(0, os.SEEK_END) == 0:
            f.write(b"\0")
    except OSError:
        pass  # otro proceso ya lo tiene bloqueado (y por tanto ya tiene contenido)


def _lock_first_byte(f) -> bool:
    """Intenta bloquear el byte 0 sin esperar. Devuelve False si lo tiene otro proceso."""
    f.seek(0)
    try:
        if os.name == "nt":
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock_first_byte(f) -> None:
    try:
        if os.name == "nt":
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


class PipelineLock:
    """
    Candado entre procesos sobre un archivo. Se puede usar con `with`:

        with PipelineLock(ruta):      # lanza PipelineBusyError si ya hay otra ejecución
            ...
    """

    def __init__(self, path):
        self.path = Path(path)
        self._file = None

    @property
    def held(self) -> bool:
        return self._file is not None

    def acquire(self, write_info: bool = True) -> bool:
        """
        Intenta tomar el candado SIN esperar. Devuelve False si lo tiene otro proceso.

        Lanza OSError si el archivo no se puede ni crear ni abrir (permisos, disco de solo lectura...).
        """
        if self._file is not None:
            return True

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)
        f = open(self.path, "r+b", buffering=0)  # sin búfer: la posición del archivo es la real
        try:
            _ensure_lock_byte(f)
            if not _lock_first_byte(f):
                f.close()
                return False
            if write_info:
                info = {"pid": os.getpid(), "since": datetime.now().isoformat(timespec="seconds")}
                f.seek(_INFO_OFFSET)
                f.truncate()
                f.write(json.dumps(info).encode("utf-8"))
        except BaseException:
            f.close()  # cerrar el archivo también libera el candado
            raise
        self._file = f
        return True

    def release(self) -> None:
        """Libera el candado. No hace nada si no se tenía."""
        f = self._file
        if f is None:
            return
        self._file = None
        try:
            f.seek(_INFO_OFFSET)
            f.truncate()  # borra los datos del dueño mientras el candado sigue siendo nuestro
        except OSError:
            pass
        _unlock_first_byte(f)
        try:
            f.close()
        except OSError:
            pass

    def __enter__(self) -> "PipelineLock":
        if not self.acquire():
            raise PipelineBusyError(describe_holder(self.path))
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


def read_holder(path) -> dict:
    """Datos informativos de quien tiene el candado ({"pid", "since"}), o {} si no hay o no se leen."""
    try:
        with open(path, "rb") as f:
            f.seek(_INFO_OFFSET)
            data = json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def describe_holder(path) -> str:
    """Mensaje para el usuario: 'Ya hay una ejecución del pipeline en curso (PID 1234, desde ...).'"""
    info = read_holder(path)
    details = []
    if info.get("pid"):
        details.append(f"PID {info['pid']}")
    if info.get("since"):
        details.append(f"desde {str(info['since']).replace('T', ' ')}")
    base = "Ya hay una ejecución del pipeline en curso"
    return f"{base} ({', '.join(details)})." if details else f"{base}."


def is_busy(path) -> bool:
    """
    ¿Hay otra ejecución en curso? Lo comprueba tomando el candado un instante y soltándolo.

    Si ni siquiera se puede abrir el archivo, devuelve False: comprobar no debe impedir trabajar
    (main.py avisará del problema al intentar tomar el candado de verdad).
    """
    lock = PipelineLock(path)
    try:
        if lock.acquire(write_info=False):
            lock.release()
            return False
    except OSError:
        return False
    return True
