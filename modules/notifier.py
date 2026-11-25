"""
modules/notifier.py
Avisos para cuando algo requiere atención, sin dependencias extra:

- Siempre se escribe en el log.
- En Windows se muestra una notificación (globo/toast) del sistema.
- Si NOTIFY_WEBHOOK_URL está en el .env, se envía también un POST JSON a esa URL
  (sirve para Discord, Slack y servicios parecidos: lleva los campos "content" y "text").

notify() nunca lanza excepciones: un aviso que falla no debe romper el programador.
"""

import json
import logging
import os
import subprocess
import urllib.request
from urllib.parse import urlparse

logger = logging.getLogger("scheduler.notifier")

APP_TITLE = "Vertical Story Video Creator"

# El texto llega por variables de entorno (no se pega en el script) para evitar
# problemas de comillas y caracteres especiales en PowerShell.
_POWERSHELL_BALLOON = (
    "Add-Type -AssemblyName System.Windows.Forms;"
    "Add-Type -AssemblyName System.Drawing;"
    "$n = New-Object System.Windows.Forms.NotifyIcon;"
    "$n.Icon = [System.Drawing.SystemIcons]::Warning;"
    "$n.Visible = $true;"
    "$n.ShowBalloonTip(10000, $env:BOT_NOTIFY_TITLE, $env:BOT_NOTIFY_MESSAGE, "
    "[System.Windows.Forms.ToolTipIcon]::Warning);"
    "Start-Sleep -Seconds 11;"
    "$n.Dispose()"
)


def _windows_notification(title: str, message: str) -> None:
    env = {**os.environ, "BOT_NOTIFY_TITLE": title[:60], "BOT_NOTIFY_MESSAGE": message[:250]}
    subprocess.run(
        [
            "powershell", "-NoProfile", "-NonInteractive",
            "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
            "-Command", _POWERSHELL_BALLOON,
        ],
        env=env,
        capture_output=True,
        timeout=25,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _send_webhook(url: str, title: str, message: str) -> None:
    if urlparse(url).scheme not in ("http", "https"):
        logger.warning("NOTIFY_WEBHOOK_URL debe empezar por http:// o https://. No se envía el aviso.")
        return
    payload = json.dumps(
        {"content": f"**{title}**\n{message}", "text": f"{title}\n{message}"},
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=10):
        pass


def notify(message: str, title: str = APP_TITLE) -> None:
    """Avisa al usuario por todos los canales disponibles. Nunca lanza excepciones."""
    logger.warning(f"🔔 {title}: {message}")

    if os.name == "nt":
        try:
            _windows_notification(title, message)
        except Exception as e:
            logger.warning(f"No se pudo mostrar la notificación de Windows: {e}")

    webhook_url = (os.getenv("NOTIFY_WEBHOOK_URL") or "").strip()
    if webhook_url:
        try:
            _send_webhook(webhook_url, title, message)
        except Exception as e:
            logger.warning(f"No se pudo enviar el aviso al webhook: {e}")
