"""
modules/transcriber.py
Transcripción del audio con marcas de tiempo por palabra (para subtítulos karaoke
y para saber dónde acaba cada frase).

Usa `faster-whisper` si está instalado (más rápido y sin PyTorch) y, si no,
`openai-whisper`. Ambos devuelven lo mismo: una lista de palabras
[{"word": " Hola", "start": 0.0, "end": 0.4}, ...].
"""

import logging
import sys

logger = logging.getLogger("reddit_bot")

WHISPER_MODEL_NAME = "base"


def _transcribe_faster_whisper(audio_path: str, language: str) -> list[dict]:
    from faster_whisper import WhisperModel

    # int8 en CPU: rápido y con muy poca pérdida de calidad. El modelo se descarga la primera vez.
    model = WhisperModel(WHISPER_MODEL_NAME, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(audio_path, language=language, word_timestamps=True)

    words = []
    for segment in segments:  # es un generador: la transcripción ocurre al recorrerlo
        for word in (segment.words or []):
            words.append({"word": word.word, "start": word.start, "end": word.end})
    return words


def _transcribe_openai_whisper(audio_path: str, language: str) -> list[dict]:
    import whisper

    model = whisper.load_model(WHISPER_MODEL_NAME)
    result = model.transcribe(audio_path, word_timestamps=True, language=language)

    words = []
    for segment in result.get("segments", []):
        for word in segment.get("words", []):
            words.append({"word": word.get("word", ""), "start": word.get("start"), "end": word.get("end")})
    return words


_BACKENDS = (
    ("faster-whisper", _transcribe_faster_whisper),
    ("openai-whisper", _transcribe_openai_whisper),
)


def transcribe_words(audio_path: str, language: str = "es") -> list[dict]:
    """
    Transcribe `audio_path` y devuelve las palabras con sus marcas de tiempo.

    Prueba faster-whisper y, si no está instalado o falla, openai-whisper.
    Lanza RuntimeError si ninguno puede hacerlo.
    """
    problems = []
    for name, backend in _BACKENDS:
        try:
            logger.info(f"   Transcribiendo con {name} (modelo '{WHISPER_MODEL_NAME}')...")
            return backend(audio_path, language)
        except ImportError as e:
            logger.info(
                f"   {name} no está instalado en este entorno ({e}). Para usarlo: "
                f'"{sys.executable}" -m pip install {name}'
            )
            problems.append(f"{name} no está disponible ({e})")
        except Exception as e:
            logger.warning(f"⚠️ {name} falló: {e}", exc_info=True)
            problems.append(f"{name}: {e}")

    raise RuntimeError(
        "No se pudo transcribir el audio. Instala faster-whisper (pip install faster-whisper) "
        "o openai-whisper. Detalle: " + " | ".join(problems)
    )
