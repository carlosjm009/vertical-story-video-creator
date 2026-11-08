"""run.py - Entrada corta para ejecutar el pipeline desde cualquier directorio."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from main import main


if __name__ == "__main__":
    # Devuelve código de salida 1 si el pipeline falla (igual que main.py)
    sys.exit(0 if main() else 1)
