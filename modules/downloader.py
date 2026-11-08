"""
modules/downloader.py
Descarga automática de vídeos de gameplay (fondo) desde los canales de YouTube
listados en data/channels.txt, usando yt-dlp.
"""

import logging

import yt_dlp
from yt_dlp.utils import MaxDownloadsReached

from config import (
    CHANNELS_FILE,
    DOWNLOAD_ARCHIVE_FILE,
    GAMEPLAY_DIR,
    list_gameplay_files,
)

logger = logging.getLogger("reddit_bot")


class _YtdlpLogger:
    """Redirige los mensajes de yt-dlp al log del bot (antes solo salían por consola y se perdían)."""

    def debug(self, msg):
        if not msg.startswith("[debug] "):
            logger.info(f"[yt-dlp] {msg}")

    def info(self, msg):
        logger.info(f"[yt-dlp] {msg}")

    def warning(self, msg):
        logger.warning(f"[yt-dlp] {msg}")

    def error(self, msg):
        logger.error(f"[yt-dlp] {msg}")


def _read_channel_urls() -> list[str]:
    text = CHANNELS_FILE.read_text(encoding="utf-8-sig")
    urls = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def ensure_gameplay_exists() -> bool:
    """
    Comprueba si hay vídeos de gameplay disponibles. Si la carpeta está vacía,
    acude a los canales de YouTube configurados y descarga automáticamente
    el siguiente vídeo disponible que no se haya descargado antes.

    Returns:
        True si al terminar hay al menos un gameplay en la carpeta.
    """
    GAMEPLAY_DIR.mkdir(parents=True, exist_ok=True)

    videos = list_gameplay_files()
    if videos:
        logger.info(f"✅ Se han encontrado {len(videos)} vídeos de gameplay listos.")
        return True

    logger.warning("⚠️ La carpeta de gameplays está vacía. Activando la descarga automática...")

    # Si no existe el archivo de canales, lo creamos con una indicación
    if not CHANNELS_FILE.exists():
        CHANNELS_FILE.parent.mkdir(parents=True, exist_ok=True)
        CHANNELS_FILE.write_text(
            "# Pega aquí URLs de canales de YouTube (ej: https://www.youtube.com/@Canal/videos)\n",
            encoding="utf-8",
        )
        logger.warning(f"⚠️ Se ha creado '{CHANNELS_FILE}'. Por favor, pon ahí la URL de un canal de YouTube.")
        return False

    urls = _read_channel_urls()
    if not urls:
        logger.error(f"❌ El archivo '{CHANNELS_FILE}' no contiene ninguna URL de canal válida.")
        return False

    ydl_opts = {
        # Mejor vídeo + mejor audio. La preferencia "res:1080" (orden de formatos, no filtro)
        # elige 1080 de lado menor si existe y, si no, el más cercano: el vídeo final es
        # 1080x1920, no hace falta bajar 4K. Funciona igual con vídeos verticales y horizontales.
        "format": "bv*+ba/b",
        "format_sort": ["res:1080"],
        # Permite descargar el script que resuelve los desafíos JS de YouTube (requiere Deno).
        # Sin él, yt-dlp avisa de que "pueden faltar formatos".
        "remote_components": ["ejs:github"],
        "outtmpl": str(GAMEPLAY_DIR / "%(id)s.%(ext)s"),
        "merge_output_format": "mp4",
        "playlistend": 20,                              # Mira hasta los 20 vídeos más recientes del canal
        "max_downloads": 1,                             # Se detiene al descargar 1 vídeo NUEVO (los archivados se saltan)
        "download_archive": str(DOWNLOAD_ARCHIVE_FILE),  # IDs ya descargados, para no repetirlos
        "ignoreerrors": True,
        "noprogress": True,
        "logger": _YtdlpLogger(),
    }

    # Recorrer los canales hasta conseguir descargar uno nuevo
    for channel_url in urls:
        logger.info(f"📥 Conectando con el canal: {channel_url}")
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([channel_url])
        except MaxDownloadsReached:
            # yt-dlp lanza esta excepción al alcanzar el límite: es señal de ÉXITO.
            logger.info("✅ Límite de descarga alcanzado (1 vídeo nuevo).")
        except Exception as e:
            logger.warning(f"⚠️ Error al intentar descargar del canal {channel_url}: {e}")
            continue

        if list_gameplay_files():
            logger.info("✅ ¡Nuevo gameplay descargado e integrado automáticamente!")
            return True

    logger.error("❌ No se pudo descargar ningún vídeo nuevo. Revisa los enlaces en 'data/channels.txt' y el log.")
    return False
