"""run.py - Entrada corta para ejecutar el pipeline desde cualquier directorio."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from main import main


if __name__ == "__main__":
    # Mismo código de salida que main.py: 0 si va bien, 1 si falla y 3 si ya hay otra ejecución en curso
    sys.exit(main())
