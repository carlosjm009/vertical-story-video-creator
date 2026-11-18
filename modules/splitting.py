"""
modules/splitting.py
Lógica "pura" (sin MoviePy ni ffmpeg) para decidir si un vídeo se sube entero o se
divide en partes y dónde cortar, preferentemente al final de una frase.
"""

import math
import textwrap
from typing import Iterable, Mapping

from modules.text_utils import clean_text_for_tts

# Signos que cierran una frase y signos de cierre que pueden ir detrás (comillas, paréntesis).
_SENTENCE_END_CHARS = ".!?…"
_CLOSERS = "\"'”’»)]}"


def part_label(index: int, total: int) -> str:
    """'Parte 2/3' (index empieza en 1)."""
    return f"Parte {index}/{total}"


# Título en pantalla junto a "Parte X/Y": caracteres por línea (con la fuente de los subtítulos
# caben unos 30 en un vídeo de 1080 px de ancho) y número máximo de líneas.
TITLE_LINE_WIDTH = 28
TITLE_MAX_LINES = 3


def part_title_lines(title, width: int = TITLE_LINE_WIDTH, max_lines: int = TITLE_MAX_LINES) -> list[str]:
    """
    Título de la historia partido en líneas para ponerlo en pantalla encima de "Parte X/Y".

    Se quitan los emojis y las marcas de Markdown (la fuente de los subtítulos no dibuja emojis) y,
    si el título no cabe en `max_lines` líneas de `width` caracteres, se acorta con "…" al final.
    Devuelve una lista vacía si no queda texto.
    """
    cleaned = " ".join(clean_text_for_tts(title or "").split())
    if not cleaned:
        return []
    return textwrap.wrap(cleaned, width=width, max_lines=max_lines, placeholder="…")


def sentence_end_times(words: Iterable[Mapping], total_duration: float | None = None) -> list[float]:
    """
    Instantes (en segundos) en los que termina una frase, a partir de las palabras
    con marcas de tiempo que devuelve el transcriptor: [{"word", "start", "end"}, ...].

    Una palabra cierra frase si termina en . ! ? o … (ignorando comillas o paréntesis
    de cierre). Devuelve la lista ordenada y sin duplicados.
    """
    ends: set[float] = set()
    for word in words:
        text = str(word.get("word", "")).strip().rstrip(_CLOSERS)
        end = word.get("end")
        if not text or end is None:
            continue
        if text[-1] in _SENTENCE_END_CHARS:
            value = float(end)
            if total_duration is not None:
                value = min(value, float(total_duration))
            ends.add(round(value, 3))
    return sorted(ends)


def compute_split_ranges(
    total_duration: float,
    sentence_ends: Iterable[float] = (),
    single_max: float = 90.0,
    part_min: float = 45.0,
    part_max: float = 90.0,
    pad: float = 0.15,
) -> list[tuple[float, float]]:
    """
    Decide cómo se divide un vídeo de `total_duration` segundos. Devuelve [(inicio, fin), ...].

    Reglas:
      1. Si dura como mucho `single_max` segundos, NO se divide: se sube tal cual.
      2. Si dura más, se divide en el menor número de partes posible (mínimo 2) para que
         ninguna pase de `part_max`, y se reparte la duración de forma equilibrada.
      3. Cada parte dura entre `part_min` y `part_max` segundos. Si los límites son
         incompatibles con la duración total (p. ej. part_min demasiado alto), `part_min`
         se rebaja lo justo para que haya solución.
      4. Cada corte se coloca en el final de frase más cercano al reparto equilibrado
         (más `pad` segundos de colchón) que respete esos límites. Si no hay ninguno, se
         corta en el punto equilibrado.
    """
    total = float(total_duration)
    if total <= single_max:
        return [(0.0, total)]

    part_max = max(float(part_max), 1.0)
    part_min = min(max(float(part_min), 0.0), part_max)

    n_parts = max(2, math.ceil(total / part_max))
    part_min = min(part_min, total / n_parts)  # regla 3: que siempre haya solución

    ends = sorted({float(e) for e in sentence_ends})

    ranges: list[tuple[float, float]] = []
    start = 0.0
    for cut_number in range(1, n_parts):
        parts_left = n_parts - cut_number + 1  # incluye la parte que se está cortando
        # Rango de cortes que permiten que ESTA parte y las restantes cumplan los límites
        lower = max(start + part_min, total - (parts_left - 1) * part_max)
        upper = min(start + part_max, total - (parts_left - 1) * part_min)
        target = start + (total - start) / parts_left  # reparto equilibrado

        candidates = [e + pad for e in ends if lower <= e + pad <= upper]
        if candidates:
            cut = min(candidates, key=lambda c: abs(c - target))
        else:
            cut = min(max(target, lower), upper)

        ranges.append((start, cut))
        start = cut
    ranges.append((start, total))
    return ranges
