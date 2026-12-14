"""
modules/publisher.py
Publicación de los vídeos generados: en local (solo registra la ruta) o en YouTube.
Las librerías de Google se importan solo cuando se publica en YouTube, así que
en modo "local" no hace falta que estén instaladas.
"""

import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Optional

from config import YOUTUBE_CLIENT_SECRETS_FILE, YOUTUBE_TOKEN_FILE, PUBLICATION_LOG_FILE

logger = logging.getLogger("reddit_bot")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

YOUTUBE_TITLE_MAX = 100          # Límite de YouTube para el título
OAUTH_TIMEOUT_SECONDS = 300      # Si nadie autoriza en el navegador, no esperar eternamente (p. ej. en el programador)


class PublishResult(NamedTuple):
    success: bool
    target: str   # ID del vídeo en YouTube o ruta del archivo local


def fit_youtube_title(title: str, suffix: str = "") -> str:
    """
    Limpia un título para YouTube (sin < >, sin saltos de línea, máx. 100 caracteres)
    y le añade `suffix` (p. ej. " (Parte 1/3)") sin que el sufijo se pierda al recortar.
    """
    title = re.sub(r"[<>]", "", title)
    title = re.sub(r"\s+", " ", title).strip() or "Historia"
    room = YOUTUBE_TITLE_MAX - len(suffix)
    if len(title) > room:
        cut = title[: max(room - 3, 1)]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        title = cut.rstrip(" ,;:.-") + "..."
    return title + suffix


def _load_publication_log() -> list:
    if os.path.exists(PUBLICATION_LOG_FILE):
        try:
            with open(PUBLICATION_LOG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def _save_publication_record(record: dict) -> None:
    os.makedirs(PUBLICATION_LOG_FILE.parent, exist_ok=True)
    history = _load_publication_log()
    history.append(record)
    with open(PUBLICATION_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=4, ensure_ascii=False)


def _record(video_path: str, platform: str, title: str, target: str, error: Optional[str]) -> None:
    _save_publication_record({
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "video_path": video_path,
        "published_target": target,
        "platform": platform,
        "title": title,
        "success": error is None,
        "error": error,
    })


def _get_youtube_credentials(token_path: Path = YOUTUBE_TOKEN_FILE):
    """Obtiene credenciales de YouTube desde el token guardado, lo renueva o inicia el flujo OAuth."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None
    if token_path.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        except Exception as exc:
            logger.warning(f"⚠️ No se pudo leer el token guardado ({exc}). Se pedirá autorización de nuevo.")

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_path.write_text(creds.to_json(), encoding="utf-8")  # Guardar el token renovado
            return creds
        except RefreshError as exc:
            # Token revocado o caducado (p. ej. apps en modo "pruebas" caducan a los 7 días)
            logger.warning(f"⚠️ No se pudo renovar el token de YouTube ({exc}). Se pedirá autorización de nuevo.")

    flow = InstalledAppFlow.from_client_secrets_file(str(YOUTUBE_CLIENT_SECRETS_FILE), SCOPES)
    logger.info(f"🔐 Se abrirá el navegador para autorizar YouTube (hay {OAUTH_TIMEOUT_SECONDS // 60} minutos).")
    creds = flow.run_local_server(port=0, timeout_seconds=OAUTH_TIMEOUT_SECONDS)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _upload_to_youtube(video_path: str, title: str) -> str:
    """Sube el vídeo a YouTube y devuelve su ID."""
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = _get_youtube_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title,
            "description": "Vídeo generado automáticamente #Shorts #Historias",
            "tags": ["shorts", "historias", "reddit", "narracion"],
            "categoryId": "24",  # 24 = Entretenimiento
        },
        "status": {
            # Se sube como "unlisted" (solo con enlace). Cambia a "public" para publicarlo abiertamente.
            "privacyStatus": "unlisted",
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, resumable=True, chunksize=-1, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    return response.get("id", video_path)


def publish_video(video_path: str, platform: str = "local", title: str = "Historia") -> PublishResult:
    """
    Publica un vídeo según la plataforma.

    Returns:
        PublishResult(success, target): en "local" siempre success=True; en
        "youtube" success=False si la subida falla (el motivo queda en el log y
        en data/published_videos.json).
    """
    video_path = str(Path(video_path).resolve())

    if platform == "local":
        logger.info(f"📦 Publicación local (sin subida): {video_path}")
        return PublishResult(True, video_path)

    if platform != "youtube":
        logger.warning(f"⚠️ Publicación aún no implementada para {platform}.")
        return PublishResult(False, video_path)

    title = fit_youtube_title(title)

    if not os.path.exists(video_path):
        raise FileNotFoundError(f"No se encontró el vídeo para publicar: {video_path}")

    if not YOUTUBE_CLIENT_SECRETS_FILE.exists():
        logger.warning(f"⚠️ Falta {YOUTUBE_CLIENT_SECRETS_FILE} para publicar en YouTube.")
        logger.warning(
            "   Genera el archivo desde Google Cloud Console y vuelve a intentarlo "
            "(ver GUIA_DE_USO.md, sección 8)."
        )
        _record(video_path, platform, title, video_path, "missing_client_secrets")
        return PublishResult(False, video_path)

    try:
        published_id = _upload_to_youtube(video_path, title)
        logger.info(f"✅ Vídeo subido a YouTube con ID: {published_id}")
        _record(video_path, platform, title, published_id, None)
        return PublishResult(True, published_id)
    except Exception as exc:
        logger.error(f"❌ Error al publicar en YouTube: {exc}")
        _record(video_path, platform, title, video_path, str(exc))
        return PublishResult(False, video_path)
