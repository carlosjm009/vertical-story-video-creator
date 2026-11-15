"""
modules/text_utils.py
Utilidades de texto "puras" (sin dependencias pesadas, fáciles de probar):

- split_title_and_body(): separa título y cuerpo de un .txt de historia.
- clean_text_for_tts(): quita emojis, marcas de Markdown y símbolos que la voz lee mal.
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

# Marcas de Markdown que la voz no debe leer ("- **Parte 2:** ...", "## Título", enlaces...).
# Las de énfasis solo se quitan cuando envuelven texto, para respetar asteriscos sueltos
# como en "f*ck" o "s*it".
_MD_RULE_RE = re.compile(r"^[ \t]*([-*_])(?:[ \t]*\1){2,}[ \t]*$", re.MULTILINE)
_MD_HEADING_RE = re.compile(r"^[ \t]*#{1,6}[ \t]+", re.MULTILINE)
_MD_QUOTE_RE = re.compile(r"^[ \t]*>[ \t]?", re.MULTILINE)
_MD_BULLET_RE = re.compile(r"^[ \t]*[-*+•][ \t]+", re.MULTILINE)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)\s]*\)")
_MD_EMPHASIS_RE = re.compile(r"(?<!\w)(\*{1,3}|_{2,3})(?=\S)(.+?)(?<=\S)\1(?!\w)")
_MD_CODE_RE = re.compile(r"`+")


def _strip_markdown(text: str) -> str:
    """Quita las marcas de Markdown más comunes y deja solo el texto."""
    text = _MD_RULE_RE.sub("", text)
    text = _MD_HEADING_RE.sub("", text)
    text = _MD_QUOTE_RE.sub("", text)
    text = _MD_BULLET_RE.sub("", text)
    text = _MD_LINK_RE.sub(r"\1", text)
    for _ in range(2):  # la segunda pasada resuelve una cursiva dentro de una negrita
        text = _MD_EMPHASIS_RE.sub(r"\2", text)
    return _MD_CODE_RE.sub("", text)


def clean_markdown(text: str) -> str:
    """
    Quita las marcas de Markdown de un texto corto (por ejemplo un título) y normaliza los
    espacios. A diferencia de clean_text_for_tts, deja los emojis: "- **Parte 2:** Hola 😀"
    queda como "Parte 2: Hola 😀".
    """
    return _SPACES_RE.sub(" ", _strip_markdown(text)).strip()


def clean_text_for_tts(text: str) -> str:
    """
    Devuelve `text` sin emojis, marcas de Markdown ni símbolos decorativos, listo para el motor
    de voz. "- **Parte 2:** Hola" queda como "Parte 2: Hola".

    Los emojis se sustituyen por un espacio y luego se normalizan los espacios,
    de modo que "Ja, ja, ja. 💀" queda como "Ja, ja, ja." y "Hola 😀, qué tal"
    como "Hola, qué tal".
    """
    text = _strip_markdown(text)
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

    Las marcas de Markdown de la primera línea ("# ", "- ", "**negrita**"...) se quitan del
    título; si no queda nada, se trata como si el archivo no tuviera título.

    Lanza ValueError si el texto está vacío.
    """
    lines = raw.strip().splitlines()
    if not lines:
        raise ValueError("el archivo está vacío")

    first = clean_markdown(lines[0])
    rest = lines[1:]

    # Si la línea siguiente al título está en blanco, es el separador título/cuerpo
    if rest and rest[0].strip() == "":
        rest = rest[1:]
    body = "\n".join(rest).strip()

    if body and first and len(first) <= max_title_chars:
        return first, body, False

    return fallback_title, "\n".join(lines).strip(), True
