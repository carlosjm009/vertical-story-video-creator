"""
run_scheduler.py - Programador del bot de vídeos.

Lanza el pipeline (main.py) cada SCHEDULER_HOURS horas (8 por defecto).

Uso:
    python run_scheduler.py          # bucle: se queda en marcha y lanza el bot cuando toca
    python run_scheduler.py --once   # comprueba una vez si toca, ejecuta si hace falta y sale
                                     # (pensado para el Programador de tareas de Windows,
                                     #  ver instalar_tarea_programada.ps1)
    python run_scheduler.py --now    # fuerza una ejecución ya, aunque no haya pasado el intervalo
    python run_scheduler.py --hours 4

Qué hace de más respecto a un simple "dormir 8 horas":
  - Recuerda cuándo fue la última ejecución (data/scheduler_state.json): reiniciar el
    programador o el PC no genera un vídeo extra ni retrasa el siguiente.
  - Si no hay historias pendientes, no lanza el pipeline: avisa UNA vez y espera a que
    añadas una (la detecta en menos de un minuto).
  - Si el pipeline tarda más de SCHEDULER_TIMEOUT_HOURS (3 por defecto), lo mata con todos
    sus procesos hijos (ffmpeg...) para que no bloquee el programador para siempre.
  - Avisa (notificación de Windows y, si lo configuras, webhook) cuando falla, se queda
    sin tiempo o se acaban las historias. Ver modules/notifier.py.
  - Evita que haya dos programadores a la vez (data/scheduler.lock).
  - Si otra ejecución del pipeline (la interfaz gráfica, run.py...) tiene el candado
    data/pipeline.lock, espera a que termine: no lo cuenta como fallo ni avisa.
  - Escribe su propio log en logs/scheduler.log.

Variables opcionales del .env: SCHEDULER_HOURS, SCHEDULER_TIMEOUT_HOURS, NOTIFY_WEBHOOK_URL.
"""

import argparse
import atexit
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Evita errores al imprimir emojis/tildes si la consola no es UTF-8 (con pythonw no hay consola)
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent
VENV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"


def _relaunch_with_project_python() -> None:
    """Si existe el entorno virtual y no es el intérprete actual, se relanza con él (config.py necesita python-dotenv)."""
    if not VENV_PYTHON.exists():
        return
    current_dir = os.path.normcase(os.path.abspath(os.path.dirname(sys.executable)))
    venv_dir = os.path.normcase(os.path.abspath(str(VENV_PYTHON.parent)))
    if current_dir == venv_dir:
        return
    completed = subprocess.run([str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]])
    sys.exit(completed.returncode)


if __name__ == "__main__":  # al importarlo (por ejemplo desde los tests) no se relanza nada
    _relaunch_with_project_python()
sys.path.insert(0, str(PROJECT_ROOT))

from config import (  # noqa: E402  (carga también el .env)
    DATA_DIR,
    LOG_DIR,
    PIPELINE_LOCK_FILE,
    STATUS_FILE,
    STORIES_DIR,
    subprocess_environment,
)
from modules.notifier import notify  # noqa: E402
from modules.pipeline_lock import EXIT_BUSY, describe_holder, is_busy  # noqa: E402


def _env_float(name: str, default: float) -> float:
    try:
        value = float((os.getenv(name) or "").strip() or default)
    except ValueError:
        return default
    return value if value > 0 else default


INTERVAL_HOURS = _env_float("SCHEDULER_HOURS", 8.0)    # Horas entre ejecuciones
TIMEOUT_HOURS = _env_float("SCHEDULER_TIMEOUT_HOURS", 3.0)  # Máximo que puede tardar una ejecución
POLL_SECONDS = 30                                      # Cada cuánto comprueba si toca (modo bucle)
LOCK_STALE_SECONDS = 300                               # Un bloqueo sin renovar en este tiempo se considera muerto

STATE_FILE = DATA_DIR / "scheduler_state.json"
LOCK_FILE = DATA_DIR / "scheduler.lock"
LOG_FILE = LOG_DIR / "scheduler.log"

logger = logging.getLogger("scheduler")

_busy_logged = False  # para avisar una sola vez (y no cada 30 s) de que el pipeline está ocupado


# ============================================================
#  Registro, estado y bloqueo
# ============================================================

def _setup_logging() -> None:
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    file_handler = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if sys.stdout is not None:  # con pythonw no hay consola
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(formatter)
        logger.addHandler(console)


def _load_state() -> dict:
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as e:
        logger.warning(f"No se pudo leer {STATE_FILE.name} ({e}). Se empieza con un estado nuevo.")
        return {}


def _save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = STATE_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(state, indent=4, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp_path, STATE_FILE)


def _acquire_lock() -> bool:
    """Crea el bloqueo. Devuelve False si otro programador lo ha renovado hace menos de 5 minutos."""
    try:
        age = time.time() - LOCK_FILE.stat().st_mtime
    except FileNotFoundError:
        age = None
    if age is not None and age < LOCK_STALE_SECONDS:
        return False
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    return True


def _touch_lock() -> None:
    try:
        LOCK_FILE.touch()
    except OSError:
        pass


def _release_lock() -> None:
    try:
        LOCK_FILE.unlink()
    except OSError:
        pass


# ============================================================
#  Ejecución del pipeline
# ============================================================

def get_python_executable() -> str:
    """Devuelve el intérprete de Python del entorno virtual si existe."""
    if VENV_PYTHON.exists():
        return str(VENV_PYTHON)
    return sys.executable


def _pending_stories() -> int:
    return len(list(STORIES_DIR.glob("*.txt")))


def _kill_process_tree(proc: subprocess.Popen) -> None:
    """Mata el proceso y todos sus hijos (ffmpeg, etc.), no solo Python."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            proc.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _write_status(status: str, stage: str, message: str) -> None:
    """Un proceso matado no puede actualizar run_status.json: lo hacemos aquí."""
    try:
        STATUS_FILE.write_text(
            json.dumps(
                {
                    "status": status,
                    "stage": stage,
                    "message": message,
                    "progress": None,
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                },
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        pass


def _last_status_message() -> str:
    try:
        data = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        return f"{data.get('stage', '?')}: {data.get('message', '')}".strip()
    except Exception:
        return ""


def run_bot() -> tuple[str, str]:
    """
    Ejecuta main.py en un proceso aparte.

    Devuelve (resultado, detalle) con resultado "ok", "failed" o "timeout".
    """
    python = get_python_executable()
    logger.info(f"🚀 Iniciando el pipeline (intérprete: {python}, tiempo máximo: {TIMEOUT_HOURS:g} h)...")

    popen_kwargs = {}
    if sys.stdout is None or not sys.stdout.isatty():
        # Sin consola (pythonw / Programador de tareas): main.py ya escribe su propio log en logs/
        popen_kwargs["stdout"] = subprocess.DEVNULL
        popen_kwargs["stderr"] = subprocess.DEVNULL
        if os.name == "nt":
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

    proc = subprocess.Popen(
        [python, str(PROJECT_ROOT / "main.py")],
        cwd=PROJECT_ROOT,
        env=subprocess_environment(),
        **popen_kwargs,
    )
    deadline = time.monotonic() + TIMEOUT_HOURS * 3600

    try:
        while True:
            try:
                code = proc.wait(timeout=POLL_SECONDS)
                break
            except subprocess.TimeoutExpired:
                _touch_lock()  # sigue vivo: que nadie piense que el bloqueo está muerto
                if time.monotonic() > deadline:
                    _kill_process_tree(proc)
                    message = f"El pipeline superó el límite de {TIMEOUT_HOURS:g} horas y se detuvo."
                    _write_status("failed", "timeout", message)
                    return "timeout", message
    except KeyboardInterrupt:
        _kill_process_tree(proc)
        raise

    if code == 0:
        return "ok", "Vídeo generado correctamente."
    if code == EXIT_BUSY:
        return "busy", "Otra ejecución del pipeline tomó el candado antes."
    return "failed", _last_status_message() or f"main.py terminó con código {code}."


def _is_due(state: dict, interval_hours: float, now: datetime) -> bool:
    last = state.get("last_run_at")
    if not last:
        return True
    try:
        last_dt = datetime.fromisoformat(last)
    except ValueError:
        return True
    if last_dt > now:  # el reloj se retrasó: no esperar indefinidamente
        return True
    return now - last_dt >= timedelta(hours=interval_hours)


def _next_run_text(state: dict, interval_hours: float) -> str:
    try:
        next_dt = datetime.fromisoformat(state["last_run_at"]) + timedelta(hours=interval_hours)
        return next_dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return "en cuanto sea posible"


def check_and_run(state: dict, interval_hours: float, force: bool = False) -> str:
    """
    Si toca (o `force`), lanza el pipeline y actualiza el estado.

    Devuelve "not_due", "busy", "no_stories", "ok", "failed" o "timeout".
    "busy" significa que otra ejecución del pipeline tiene el candado: no se cuenta como
    ejecución ni como fallo, y se volverá a intentar en la siguiente comprobación.
    """
    global _busy_logged

    now = datetime.now()
    if not force and not _is_due(state, interval_hours, now):
        return "not_due"

    if is_busy(PIPELINE_LOCK_FILE):
        if not _busy_logged:
            logger.info(f"⏳ Toca ejecutar, pero {describe_holder(PIPELINE_LOCK_FILE)} Se reintentará en cuanto termine.")
            _busy_logged = True
        return "busy"
    _busy_logged = False

    if _pending_stories() == 0:
        if not state.get("no_stories_notified"):
            logger.warning(f"No hay historias pendientes en {STORIES_DIR}. Se esperará a que añadas alguna.")
            notify("No quedan historias pendientes. Añade un .txt a data/stories/ para que el bot siga publicando.")
            state["no_stories_notified"] = True
            _save_state(state)
        return "no_stories"

    previous = {key: state.get(key) for key in ("last_run_at", "last_status")}
    state["no_stories_notified"] = False
    state["last_run_at"] = now.isoformat(timespec="seconds")
    state["last_status"] = "running"
    _save_state(state)

    result, detail = run_bot()

    if result == "busy":
        # Otro proceso se quedó con el candado justo entre la comprobación y el arranque:
        # este ciclo no cuenta, así que se deja el estado como estaba.
        for key, value in previous.items():
            if value is None:
                state.pop(key, None)
            else:
                state[key] = value
        _save_state(state)
        logger.info(f"⏳ {detail} Se reintentará en la siguiente comprobación.")
        return "busy"

    state["last_status"] = result
    state["last_message"] = detail
    state["last_finished_at"] = datetime.now().isoformat(timespec="seconds")

    if result == "ok":
        state["consecutive_failures"] = 0
        logger.info(f"✅ Ciclo completado con éxito. Próxima ejecución: {_next_run_text(state, interval_hours)}.")
        if _pending_stories() == 0:
            notify("Se ha procesado la última historia pendiente. Añade más .txt a data/stories/.")
            state["no_stories_notified"] = True  # ya se ha avisado: no repetirlo en la siguiente comprobación
    else:
        failures = int(state.get("consecutive_failures", 0)) + 1
        state["consecutive_failures"] = failures
        logger.error(f"❌ El ciclo falló ({result}): {detail}")
        notify(f"El ciclo falló ({failures} seguido(s)): {detail} Revisa logs/ y data/run_status.json.")

    _save_state(state)
    return result


# ============================================================
#  Punto de entrada
# ============================================================

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Programador del bot de vídeos de historias.")
    parser.add_argument("--once", action="store_true", help="comprobar una vez si toca, ejecutar si hace falta y salir")
    parser.add_argument("--now", action="store_true", help="forzar una ejecución ahora aunque no haya pasado el intervalo")
    parser.add_argument("--hours", type=float, default=INTERVAL_HOURS, help=f"horas entre ejecuciones (por defecto {INTERVAL_HOURS:g})")
    args = parser.parse_args()
    if args.hours <= 0:
        parser.error("--hours debe ser mayor que 0")
    return args


def main() -> int:
    args = _parse_args()
    _setup_logging()

    if not _acquire_lock():
        if args.once:
            # Con la tarea de Windows, esta comprobación se repite cada pocos minutos mientras
            # un ciclo largo sigue en marcha: es lo normal, no un error.
            logger.info("Ya hay una ejecución en curso (data/scheduler.lock): se omite esta comprobación.")
            return 0
        logger.error("Ya hay otro programador en marcha (data/scheduler.lock). No se inicia este.")
        return 1
    atexit.register(_release_lock)

    state = _load_state()
    force = args.now

    try:
        if args.once:
            result = check_and_run(state, args.hours, force)
            return 1 if result in ("failed", "timeout") else 0

        logger.info("=" * 60)
        logger.info("🕒 PROGRAMADOR — Bot de Vídeos Automatizado")
        logger.info(f"✨ Se ejecutará cada {args.hours:g} horas. Próxima ejecución: {_next_run_text(state, args.hours)}.")
        logger.info("⚠️ Deja esta ventana abierta. Para detenerlo, pulsa Ctrl + C.")
        logger.info("=" * 60)

        while True:
            if check_and_run(state, args.hours, force) != "busy":
                force = False  # si estaba ocupado, `--now` sigue pendiente
            _touch_lock()
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        logger.info("🛑 Programador detenido manualmente por el usuario.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
