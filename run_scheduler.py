"""run_scheduler.py - Programador 24/7: lanza el pipeline ahora y luego cada HOURS_INTERVAL horas."""

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Evita errores al imprimir emojis/tildes si la consola no es UTF-8
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent
VENV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"

# Intervalo entre ejecuciones (ejemplo: cada 8 horas se lanzará un nuevo vídeo)
HOURS_INTERVAL = 8
SECONDS_INTERVAL = HOURS_INTERVAL * 3600


def get_python_executable() -> str:
    """Devuelve el intérprete de Python del entorno virtual si existe."""
    if VENV_PYTHON.exists():
        return str(VENV_PYTHON)
    return sys.executable


def run_bot() -> None:
    """Ejecuta main.py en un proceso aparte y comprueba su código de salida."""
    print(f"\n🚀 [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Iniciando ciclo automático del bot...")
    print(f"🐍 Intérprete usado: {get_python_executable()}")

    try:
        # main.py termina con código 1 si el pipeline falla, así que check=True lo detecta
        subprocess.run(
            [get_python_executable(), str(PROJECT_ROOT / "main.py")],
            cwd=PROJECT_ROOT,
            check=True,
        )
        print(f"✅ [{datetime.now().strftime('%H:%M:%S')}] Ciclo completado con éxito.")
    except subprocess.CalledProcessError as e:
        print(
            f"❌ [{datetime.now().strftime('%H:%M:%S')}] El ciclo falló (código {e.returncode}). "
            "Revisa logs/ y data/run_status.json. El programador seguirá funcionando."
        )
    except Exception as e:
        print(f"❌ [{datetime.now().strftime('%H:%M:%S')}] Error inesperado: {e}")


def main() -> None:
    print("=" * 60)
    print("🕒 PROGRAMADOR 24/7 — Bot de Vídeos Automatizado")
    print(f"✨ El bot se ejecutará automáticamente cada {HOURS_INTERVAL} horas.")
    print("⚠️ Deja esta ventana abierta en segundo plano. Para detenerlo, pulsa Ctrl + C.")
    print("=" * 60)

    try:
        run_bot()  # Primera ejecución inmediata al arrancar
        while True:
            print(f"\n💤 Durmiendo... Próxima ejecución en {HOURS_INTERVAL} horas.")
            time.sleep(SECONDS_INTERVAL)
            run_bot()
    except KeyboardInterrupt:
        print("\n🛑 Programador detenido manualmente por el usuario.")


if __name__ == "__main__":
    main()
