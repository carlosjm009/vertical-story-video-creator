"""
config.py
Configuración central del proyecto: constantes, rutas y validaciones.
Todos los módulos importan de aquí para no repetir valores "hardcodeados".
"""

import os
import re
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
_EXTERNAL_ENV_KEYS = frozenset(os.environ)

load_dotenv(ENV_FILE)  # Carga las variables del archivo .env (en la raíz del proyecto)

_DOTENV_KEYS = frozenset(
    key
    for key, value in dotenv_values(ENV_FILE).items()
    # Si la variable ya existía pero con el mismo valor que en el .env (p. ej. la terminal de
    # VS Code con python.terminal.useEnvFile), también se considera que viene del .env.
    if value is not None and (key not in _EXTERNAL_ENV_KEYS or os.environ.get(key) == value)
)


def subprocess_environment() -> dict[str, str]:
    """Prepara un entorno hijo para que lea el .env actual sin heredar valores obsoletos."""
    env = os.environ.copy()
    for key in _DOTENV_KEYS:
        env.pop(key, None)
    return env


# --- Rutas del proyecto (todas absolutas, no dependen del directorio de trabajo) ---
ASSETS_DIR = BASE_DIR / "assets"
AUDIO_DIR = ASSETS_DIR / "audio"
GAMEPLAY_DIR = ASSETS_DIR / "gameplay"              # Aquí van los clips de fondo (Minecraft/GTA...)
USED_GAMEPLAY_DIR = ASSETS_DIR / "used_gameplays"   # Clips ya agotados
OUTPUT_DIR = ASSETS_DIR / "output"                  # Vídeos finales
USED_DIR = ASSETS_DIR / "usadas"                    # Lo ya usado (audios, maestros, vídeos subidos...): el usuario decide cuándo borrarlo
DATA_DIR = BASE_DIR / "data"
TEMP_DIR = ASSETS_DIR / "tmp"   # Archivos temporales (p. ej. los textos de las etiquetas de parte)
LOG_DIR = BASE_DIR / "logs"

# Historias: un archivo .txt por historia. Las pendientes están en STORIES_DIR
# y, al completarse, se mueven a USED_STORIES_DIR.
STORIES_DIR = DATA_DIR / "stories"
USED_STORIES_DIR = STORIES_DIR / "usadas"

# Archivos de estado / historial
USED_POSTS_FILE = DATA_DIR / "used_posts.json"
STORY_HISTORY_FILE = DATA_DIR / "story_history.json"
PROGRESS_FILE = DATA_DIR / "video_progress.json"
STATUS_FILE = DATA_DIR / "run_status.json"
PUBLICATION_LOG_FILE = DATA_DIR / "published_videos.json"
PIPELINE_LOCK_FILE = DATA_DIR / "pipeline.lock"   # Candado: solo una ejecución del pipeline a la vez

# Descarga de gameplays
CHANNELS_FILE = DATA_DIR / "channels.txt"
DOWNLOAD_ARCHIVE_FILE = DATA_DIR / "downloaded_archive.txt"

# YouTube
YOUTUBE_CLIENT_SECRETS_FILE = DATA_DIR / "client_secrets.json"
YOUTUBE_TOKEN_FILE = DATA_DIR / "youtube_token.json"

# Crea las carpetas necesarias si no existen
for _folder in (
    AUDIO_DIR, GAMEPLAY_DIR, USED_GAMEPLAY_DIR, OUTPUT_DIR, USED_DIR, TEMP_DIR,
    DATA_DIR, LOG_DIR, STORIES_DIR, USED_STORIES_DIR,
):
    _folder.mkdir(parents=True, exist_ok=True)


# --- Vídeos de fondo ---
GAMEPLAY_EXTENSIONS = (".mp4", ".mov", ".avi", ".webm")

# yt-dlp deja a veces fragmentos sueltos tipo "ID.f137.mp4" cuando se interrumpe
# una descarga: no son vídeos completos y hay que ignorarlos.
_YTDLP_FRAGMENT_RE = re.compile(r"\.f\d+\.[^.]+$", re.IGNORECASE)


def list_gameplay_files() -> list[Path]:
    """Devuelve los gameplays utilizables de GAMEPLAY_DIR, ordenados por nombre."""
    if not GAMEPLAY_DIR.exists():
        return []
    return sorted(
        (
            p for p in GAMEPLAY_DIR.iterdir()
            if p.is_file()
            and p.suffix.lower() in GAMEPLAY_EXTENSIONS
            and not _YTDLP_FRAGMENT_RE.search(p.name)
        ),
        key=lambda p: p.name.lower(),
    )


# --- Configuración TTS ---
# Se leen del .env (la pestaña Configuración de la GUI los guarda ahí).
# Prueba otras voces con: python modules/tts.py --list-voices
def _env_str(name: str, default: str) -> str:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else default


TTS_VOICE = _env_str("TTS_VOICE", "es-ES-AlvaroNeural")  # Alternativas: es-ES-ElviraNeural, es-MX-DaliaNeural
TTS_RATE = _env_str("TTS_RATE", "+0%")                    # Velocidad, ej. "+10%" o "-10%"
TTS_PITCH = _env_str("TTS_PITCH", "+0Hz")                 # Tono, ej. "+5Hz" o "-5Hz"

# --- Troceado en partes (Shorts/TikTok) ---
def _env_int(name: str, default: int) -> int:
    try:
        return int(_env_str(name, str(default)))
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    value = _env_str(name, "true" if default else "false").lower()
    return value in {"1", "true", "yes", "y", "si", "sí", "on"}


# Un vídeo de hasta SINGLE_VIDEO_MAX_SECONDS se sube entero. Si dura más, se divide en el menor
# número de partes posible y cada una dura entre PART_MIN_SECONDS y PART_MAX_SECONDS.
SINGLE_VIDEO_MAX_SECONDS = _env_int("SINGLE_VIDEO_MAX_SECONDS", 90)
PART_MIN_SECONDS = _env_int("PART_MIN_SECONDS", 45)
PART_MAX_SECONDS = _env_int("PART_MAX_SECONDS", 90)
SHOW_PART_LABEL = _env_bool("SHOW_PART_LABEL", True)  # Escribe "Parte 1/3" en la parte superior de cada parte
SHOW_PART_TITLE = _env_bool("SHOW_PART_TITLE", True)  # Pone el título de la historia encima de "Parte 1/3"

# --- Velocidad y calidad del render (x264) ---
# Un preset más lento comprime algo mejor pero tarda mucho más. Un CRF más alto da archivos más
# pequeños con algo menos de calidad (18 = casi sin pérdida visible; 23 = valor por defecto de x264).
# Se aplican al vídeo maestro (MoviePy) y al troceado (ffmpeg).
X264_PRESETS = (
    "ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow",
)
RENDER_PRESET = _env_str("RENDER_PRESET", "veryfast").lower()
RENDER_CRF = _env_int("RENDER_CRF", 18)

# --- Archivo de lo usado (modules/cleanup.py) ---
# El bot ya no borra nada solo: al terminar cada ciclo MUEVE los audios, los maestros huérfanos y los
# temporales a assets/usadas/ (USED_DIR), y la interfaz avisa de cuánto ocupa para que el usuario decida
# borrarlo. Los vídeos finales pasan a usadas solo cuando el usuario los marca como subidos.
# ARCHIVE_USED_FILES=false desactiva incluso ese movimiento.
ARCHIVE_USED_FILES = _env_bool("ARCHIVE_USED_FILES", True)

# --- Backend y publicación ---
PUBLISH_PLATFORM = _env_str("PUBLISH_PLATFORM", "local").lower()
VIDEO_TITLE_TEMPLATE = _env_str("VIDEO_TITLE_TEMPLATE", "Historia: {title}")


def validate_backend_settings() -> list[str]:
    """Devuelve una lista de errores de configuración (vacía si todo está bien)."""
    errors = []

    if PUBLISH_PLATFORM not in {"local", "youtube"}:
        errors.append(f"PUBLISH_PLATFORM debe ser 'local' o 'youtube', no '{PUBLISH_PLATFORM}'.")

    if PUBLISH_PLATFORM == "youtube" and not YOUTUBE_CLIENT_SECRETS_FILE.exists():
        errors.append(f"Falta el archivo de credenciales de YouTube: {YOUTUBE_CLIENT_SECRETS_FILE}")

    try:
        VIDEO_TITLE_TEMPLATE.format(title="x")
    except (KeyError, IndexError, ValueError) as exc:
        errors.append(
            f"VIDEO_TITLE_TEMPLATE no es válida ({exc!r}). "
            "Usa únicamente {title} como marcador de posición."
        )

    for name, value in (
        ("SINGLE_VIDEO_MAX_SECONDS", SINGLE_VIDEO_MAX_SECONDS),
        ("PART_MIN_SECONDS", PART_MIN_SECONDS),
        ("PART_MAX_SECONDS", PART_MAX_SECONDS),
    ):
        raw = os.getenv(name)
        if raw and not raw.strip().isdigit():
            errors.append(f"{name} debe ser un número entero de segundos, no '{raw}'.")
        elif not 20 <= value <= 180:
            errors.append(f"{name} debe estar entre 20 y 180 segundos, no {value}.")
    if PART_MIN_SECONDS > PART_MAX_SECONDS:
        errors.append(
            f"PART_MIN_SECONDS ({PART_MIN_SECONDS}) no puede ser mayor que PART_MAX_SECONDS ({PART_MAX_SECONDS})."
        )

    if RENDER_PRESET not in X264_PRESETS:
        errors.append(f"RENDER_PRESET debe ser uno de {', '.join(X264_PRESETS)}, no '{RENDER_PRESET}'.")
    raw_crf = os.getenv("RENDER_CRF")
    if raw_crf and not raw_crf.strip().isdigit():
        errors.append(f"RENDER_CRF debe ser un número entero, no '{raw_crf}'.")
    elif not 14 <= RENDER_CRF <= 30:
        errors.append(f"RENDER_CRF debe estar entre 14 y 30, no {RENDER_CRF}.")

    if not re.fullmatch(r"[+-]\d+%", TTS_RATE):
        errors.append(f"TTS_RATE debe tener el formato '+10%' o '-10%', no '{TTS_RATE}'.")
    if not re.fullmatch(r"[+-]\d+Hz", TTS_PITCH):
        errors.append(f"TTS_PITCH debe tener el formato '+5Hz' o '-5Hz', no '{TTS_PITCH}'.")

    return errors


def _format_env_value(value) -> str:
    """Formatea un valor para el .env, entrecomillándolo si hace falta."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    if text == "" or text != text.strip() or any(ch in text for ch in ('#', '"', "'", "\\")):
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def save_env_config(updates: dict) -> None:
    """
    Guarda/modifica variables en el archivo .env.
    'updates' es un dict {CLAVE: valor}.
    Si el valor es None, elimina la clave del .env.
    """
    env_path = ENV_FILE
    lines = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    # Primero actualizar las líneas existentes
    modified_keys = set()
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#"):
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                val = updates[key]
                if val is not None:
                    new_lines.append(f"{key}={_format_env_value(val)}")
                # Si es None, se omite la línea (equivale a borrarla)
                modified_keys.add(key)
                continue
        new_lines.append(line)

    # Añadir las claves nuevas que no existían
    for key, val in updates.items():
        if val is not None and key not in modified_keys:
            new_lines.append(f"{key}={_format_env_value(val)}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
