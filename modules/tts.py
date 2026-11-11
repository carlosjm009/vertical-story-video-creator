"""
modules/tts.py
Módulo 2: Texto a Voz (TTS).

Convierte el título + cuerpo de la historia en un único archivo MP3
usando edge-tts (voces neuronales gratuitas de Microsoft Edge, sin API key).
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path
from typing import List

import edge_tts

# Permite ejecutar este archivo directamente (python modules/tts.py) y que
# encuentre config.py, que está en la carpeta raíz del proyecto.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import AUDIO_DIR, TTS_PITCH, TTS_RATE, TTS_VOICE
from modules.text_utils import clean_text_for_tts

logger = logging.getLogger("reddit_bot")

MAX_ATTEMPTS = 3          # edge-tts depende de un servicio online y a veces falla puntualmente
RETRY_WAIT_SECONDS = 5


async def _generate_audio(text: str, output_path: str, voice: str, rate: str, pitch: str) -> None:
    """Llamada async real a edge-tts. edge-tts SOLO funciona de forma asíncrona."""
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(output_path)


def _build_script(title: str, body: str, narrate_title: bool = True) -> str:
    """
    Prepara el texto que lee la voz.

    Quita emojis y símbolos decorativos (la voz los lee mal o los salta con pausas raras).
    Con `narrate_title=True` une título y cuerpo con una pausa, sin duplicar la puntuación
    final del título; con False (título generado a partir del nombre del archivo) solo
    se narra el cuerpo.
    """
    title = clean_text_for_tts(title)
    body = clean_text_for_tts(body)
    if not narrate_title or not title:
        return body
    if title[-1] not in ".!?…:;":
        title += "."
    # Los "..." generan una pausa natural entre el título y el cuerpo.
    return f"{title} ... {body}"


def text_to_speech(
    title: str,
    body: str,
    output_filename: str,
    voice: str = TTS_VOICE,
    rate: str = TTS_RATE,
    pitch: str = TTS_PITCH,
    narrate_title: bool = True,
) -> str:
    """
    Genera un MP3 narrando "título + pausa + cuerpo" (o solo el cuerpo si
    `narrate_title` es False).

    Args:
        title: título de la historia.
        body: cuerpo de la historia.
        output_filename: nombre del archivo, ej. "abc123.mp3".
        narrate_title: si es False, no se lee el título (p. ej. si se generó a partir del nombre del archivo).

    Returns:
        Ruta absoluta del archivo de audio generado (dentro de AUDIO_DIR).
    """
    script_text = _build_script(title, body, narrate_title=narrate_title)
    if not script_text:
        raise ValueError("No hay texto que narrar (la historia está vacía o solo tiene emojis).")
    output_path = str(AUDIO_DIR / output_filename)

    last_error = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            asyncio.run(_generate_audio(script_text, output_path, voice, rate, pitch))
            if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
                raise RuntimeError("edge-tts terminó sin generar audio")
            logger.info(f"[tts] Audio generado en: {output_path}")
            return output_path
        except Exception as e:
            last_error = e
            logger.warning(f"⚠️ [tts] Intento {attempt}/{MAX_ATTEMPTS} fallido: {e}")
            if os.path.exists(output_path) and os.path.getsize(output_path) == 0:
                os.remove(output_path)
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_WAIT_SECONDS)

    raise RuntimeError(f"No se pudo generar el audio tras {MAX_ATTEMPTS} intentos: {last_error}")


async def _list_spanish_voices() -> List[dict]:
    """Devuelve solo las voces en español disponibles en edge-tts."""
    voices = await edge_tts.list_voices()
    return [v for v in voices if v["Locale"].startswith("es-")]


def list_spanish_voices() -> None:
    """Utilidad de consola para ver qué voces en español puedes usar."""
    voices = asyncio.run(_list_spanish_voices())
    for v in voices:
        print(f"{v['ShortName']:<25} {v['Gender']:<8} {v['Locale']}")


if __name__ == "__main__":
    if "--list-voices" in sys.argv:
        list_spanish_voices()
    else:
        # Prueba rápida y aislada del módulo: python modules/tts.py
        ruta = text_to_speech(
            title="Título de prueba",
            body=(
                "Este es un cuerpo de historia de prueba para comprobar que "
                "la voz en español funciona correctamente."
            ),
            output_filename="test_audio.mp3",
        )
        print(f"Archivo de prueba creado en: {ruta}")
