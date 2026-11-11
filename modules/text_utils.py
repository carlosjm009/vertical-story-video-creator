"""
modules/text_utils.py
Utilidades de texto "puras" (sin dependencias pesadas, fáciles de probar):

- split_title_and_body(): separa título y cuerpo de un .txt de historia.
- clean_text_for_tts(): quita emojis y símbolos que la voz lee mal.
"""

import re

# Si la primera línea del .txt supera esta longitud, no se considera un título
# (suele ser el primer párrafo de la historia pegado sin título).
MAX_TITLE_CHARS = 150

# Rangos Unicode de emojis y pictogramas, más los "pegamentos" que los acompañan
# (selectores de variación, unión de ancho cero, teclas, etiquetas de banderas).
_EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001FAFF"  # mahjong, cartas, emoticonos, transporte, símbolos suplementarios
    "\U0001F1E6-\U0001F1FF"  # banderas (indicadores regionales)
    "\U00002600-\U000027BF"  # símbolos varios y dingbats (☀ ✔ ❤ ✨ ...)
    "\U00002B00-\U00002BFF"  # flechas y estrellas (⭐ ⬆ ...)
    "\U00002300-\U000023FF"  # técnicos (⌚ ⏰ ⏳ ...)
    "\U000025A0-\U000025FF"  # formas geométricas (▶ ◀ ...)
    "\U0000203C\U00002049"   # ‼ ⁉
    "\U0000FE00-\U0000FE0F"  # selectores de variación
    "\U0000200D\U000020E3"   # unión de ancho cero y marco de tecla
    "\U000E0020-\U000E007F"  # etiquetas
    "]+"
)

_SPACES_RE = re.compile(r"[ \t]+")
_SPACE_AROUND_NEWLINE_RE = re.compile(r" *\n *")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"[ \t]+([,.;:!?…])")
_MANY_NEWLINES_RE = re.compile(r"\n{3,}")


def clean_text_for_tts(text: str) -> str:
    """
    Devuelve `text` sin emojis ni símbolos decorativos, listo para el motor de voz.

    Los emojis se sustituyen por un espacio y luego se normalizan los espacios,
    de modo que "Ja, ja, ja. 💀" queda como "Ja, ja, ja." y "Hola 😀, qué tal"
    como "Hola, qué tal".
    """
    text = _EMOJI_RE.sub(" ", text)
    text = text.replace(" ", " ")
    text = _SPACES_RE.sub(" ", text)
    text = _SPACE_AROUND_NEWLINE_RE.sub("\n", text)
    text = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)
    text = _MANY_NEWLINES_RE.sub("\n\n", text)
    return text.strip()


def title_from_filename(stem: str) -> str:
    """'historia_01' -> 'Historia 01' (solo se pone en mayúscula la primera letra)."""
    name = stem.replace("_", " ").replace("-", " ").strip()
    return (name[:1].upper() + name[1:]) if name else "Historia"


def split_title_and_body(
    raw: str,
    fallback_title: str,
    max_title_chars: int = MAX_TITLE_CHARS,
) -> tuple[str, str, bool]:
    """
    Separa el contenido de un .txt en (título, cuerpo, título_generado).

    - Caso normal: la primera línea es un título corto y el resto es el cuerpo.
    - Si no hay cuerpo aparte, o la primera línea es demasiado larga para ser un
      título (probablemente es el primer párrafo), TODO el texto es el cuerpo y
      el título es `fallback_title` (título_generado=True). Ese título sirve para
      nombrar/publicar el vídeo, pero no tiene por qué narrarse.

    Lanza ValueError si el texto está vacío.
    """
    lines = raw.strip().splitlines()
    if not lines:
        raise ValueError("el archivo está vacío")

    first = lines[0].strip()
    rest = lines[1:]

    # Si la línea siguiente al título está en blanco, es el separador título/cuerpo
    if rest and rest[0].strip() == "":
        rest = rest[1:]
    body = "\n".join(rest).strip()

    if body and len(first) <= max_title_chars:
        return first, body, False

    return fallback_title, "\n".join(lines).strip(), True
