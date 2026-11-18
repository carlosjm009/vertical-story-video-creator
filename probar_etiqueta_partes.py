"""
probar_etiqueta_partes.py
Prueba visual de la etiqueta de las partes (título de la historia + "Parte X/Y") sobre un vídeo
que ya tengas, sin pasar por todo el pipeline. Uso, desde la carpeta del proyecto:

    .venv/Scripts/python.exe probar_etiqueta_partes.py assets/output/mi_video.mp4
    .venv/Scripts/python.exe probar_etiqueta_partes.py assets/output/mi_video.mp4 "Otro título"

Trabaja sobre una copia en assets/tmp/ y deja ahí las partes (prueba_etiqueta_part1.mp4, ...),
de 20 a 30 segundos cada una. Ábrelas para comprobar que el título cabe y se lee bien, y bórralas
después. No toca assets/output/ ni ningún archivo de estado. Si el título no se puede dibujar,
el log avisa y la parte sale solo con "Parte X/Y" (o sin etiqueta).
"""

import logging
import shutil
import sys

from config import TEMP_DIR
from modules.video_editor import split_video_into_parts

# Un título largo y con comillas, dos puntos y porcentaje, para comprobar que no rompe el filtro
DEFAULT_TITLE = "Mi novio me engaña con mi madre: la verdad (100% real, y con 'comillas')"


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    source = sys.argv[1]
    title = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_TITLE

    copy_path = TEMP_DIR / "prueba_etiqueta.mp4"
    shutil.copy2(source, copy_path)

    parts = split_video_into_parts(
        str(copy_path),
        sentence_ends=[],
        show_label=True,
        single_max=20,
        part_min=20,
        part_max=30,
        title=title,
        show_title=True,
    )

    print("Partes generadas:")
    for part in parts:
        print(f"  {part}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
