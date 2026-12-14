"""Tests de config.py: validaciones del .env y utilidades para leerlo y guardarlo.

Se sustituyen las variables y rutas de config por valores de prueba: no se lee ni se escribe
el .env real.
"""

import contextlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config

_VALID_SETTINGS = {
    "PUBLISH_PLATFORM": "local",
    "VIDEO_TITLE_TEMPLATE": "Historia: {title}",
    "SINGLE_VIDEO_MAX_SECONDS": 90,
    "PART_MIN_SECONDS": 45,
    "PART_MAX_SECONDS": 90,
    "TTS_RATE": "+0%",
    "TTS_PITCH": "+0Hz",
    "RENDER_PRESET": "veryfast",
    "RENDER_CRF": 18,
}


class ValidateBackendSettingsTests(unittest.TestCase):
    def setUp(self):
        # validate_backend_settings mira también las variables de entorno en bruto: se quitan las
        # del .env real para que los tests no dependan de la configuración de quien los ejecute.
        env = {key: value for key, value in os.environ.items() if key not in _VALID_SETTINGS}
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def errors(self, **overrides):
        values = {**_VALID_SETTINGS, **overrides}
        with contextlib.ExitStack() as stack:
            for name, value in values.items():
                stack.enter_context(mock.patch.object(config, name, value))
            return config.validate_backend_settings()

    def assertHasError(self, errors, text):
        self.assertTrue(any(text in error for error in errors), f"No hay ningún error con '{text}': {errors}")

    def test_valid_settings_give_no_errors(self):
        self.assertEqual(self.errors(), [])

    def test_unknown_platform(self):
        self.assertHasError(self.errors(PUBLISH_PLATFORM="ftp"), "PUBLISH_PLATFORM")

    def test_youtube_requires_the_credentials_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no_existe.json"
            present = Path(tmp) / "client_secrets.json"
            present.write_text("{}", encoding="utf-8")

            with mock.patch.object(config, "YOUTUBE_CLIENT_SECRETS_FILE", missing):
                self.assertHasError(self.errors(PUBLISH_PLATFORM="youtube"), "credenciales de YouTube")
            with mock.patch.object(config, "YOUTUBE_CLIENT_SECRETS_FILE", present):
                self.assertEqual(self.errors(PUBLISH_PLATFORM="youtube"), [])

    def test_invalid_title_templates(self):
        for template in ("{titulo}", "{title", "{}"):
            with self.subTest(template=template):
                self.assertHasError(self.errors(VIDEO_TITLE_TEMPLATE=template), "VIDEO_TITLE_TEMPLATE")

    def test_durations_outside_the_allowed_range(self):
        for name, value in (
            ("SINGLE_VIDEO_MAX_SECONDS", 10),
            ("PART_MIN_SECONDS", 19),
            ("PART_MAX_SECONDS", 181),
        ):
            with self.subTest(name=name, value=value):
                self.assertHasError(self.errors(**{name: value}), "entre 20 y 180")

    def test_part_min_cannot_be_greater_than_part_max(self):
        self.assertHasError(self.errors(PART_MIN_SECONDS=80, PART_MAX_SECONDS=60), "no puede ser mayor")

    def test_durations_that_are_not_whole_numbers(self):
        with mock.patch.dict(os.environ, {"PART_MIN_SECONDS": "abc"}):
            self.assertHasError(self.errors(), "número entero")

    def test_tts_rate_and_pitch_formats(self):
        self.assertHasError(self.errors(TTS_RATE="10%"), "TTS_RATE")
        self.assertHasError(self.errors(TTS_PITCH="5Hz"), "TTS_PITCH")
        self.assertEqual(self.errors(TTS_RATE="-10%", TTS_PITCH="+5Hz"), [])

    def test_render_preset_must_be_a_known_x264_preset(self):
        self.assertHasError(self.errors(RENDER_PRESET="ultrarapido"), "RENDER_PRESET")
        for preset in ("ultrafast", "veryfast", "medium", "veryslow"):
            with self.subTest(preset=preset):
                self.assertEqual(self.errors(RENDER_PRESET=preset), [])

    def test_render_crf_outside_the_allowed_range(self):
        for value in (10, 13, 31, 40):
            with self.subTest(value=value):
                self.assertHasError(self.errors(RENDER_CRF=value), "entre 14 y 30")
        for value in (14, 18, 23, 30):
            with self.subTest(value=value):
                self.assertEqual(self.errors(RENDER_CRF=value), [])

    def test_render_crf_that_is_not_a_whole_number(self):
        with mock.patch.dict(os.environ, {"RENDER_CRF": "alto"}):
            self.assertHasError(self.errors(), "RENDER_CRF debe ser un número entero")


    def test_used_folder_is_inside_assets_and_archiving_is_on_by_default(self):
        self.assertEqual(config.USED_DIR.name, "usadas")
        self.assertEqual(config.USED_DIR.parent, config.ASSETS_DIR)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ARCHIVE_USED_FILES", None)
            self.assertTrue(config._env_bool("ARCHIVE_USED_FILES", True))


class EnvHelpersTests(unittest.TestCase):
    def test_subprocess_environment_drops_dotenv_values_but_keeps_system_values(self):
        with mock.patch.dict(
            os.environ,
            {
                "UT_DOTENV_VALUE": "obsoleto",
                "UT_SYSTEM_VALUE": "del sistema",
            },
        ), mock.patch.object(config, "_DOTENV_KEYS", {"UT_DOTENV_VALUE"}):
            child_env = config.subprocess_environment()
            self.assertEqual(os.environ["UT_DOTENV_VALUE"], "obsoleto")

        self.assertNotIn("UT_DOTENV_VALUE", child_env)
        self.assertEqual(child_env["UT_SYSTEM_VALUE"], "del sistema")

    def test_env_int_reads_integers_and_falls_back_to_the_default(self):
        with mock.patch.dict(os.environ, {"UT_ENV_INT": " 12 "}):
            self.assertEqual(config._env_int("UT_ENV_INT", 5), 12)
        with mock.patch.dict(os.environ, {"UT_ENV_INT": "abc"}):
            self.assertEqual(config._env_int("UT_ENV_INT", 5), 5)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("UT_ENV_INT", None)
            self.assertEqual(config._env_int("UT_ENV_INT", 5), 5)

    def test_env_bool_accepts_the_usual_spellings(self):
        for text in ("true", "TRUE", "1", "yes", "sí", "on"):
            with self.subTest(text=text), mock.patch.dict(os.environ, {"UT_ENV_BOOL": text}):
                self.assertTrue(config._env_bool("UT_ENV_BOOL", False))
        for text in ("false", "no", "0", "off"):
            with self.subTest(text=text), mock.patch.dict(os.environ, {"UT_ENV_BOOL": text}):
                self.assertFalse(config._env_bool("UT_ENV_BOOL", True))

    def test_env_bool_uses_the_default_when_unset(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("UT_ENV_BOOL", None)
            self.assertTrue(config._env_bool("UT_ENV_BOOL", True))
            self.assertFalse(config._env_bool("UT_ENV_BOOL", False))

    def test_format_env_value_quotes_only_when_needed(self):
        self.assertEqual(config._format_env_value("a b"), "a b")
        self.assertEqual(config._format_env_value("con # almohadilla"), '"con # almohadilla"')
        self.assertEqual(config._format_env_value(""), '""')
        self.assertEqual(config._format_env_value('di "hola"'), '"di \\"hola\\""')
        self.assertEqual(config._format_env_value("dos\nlíneas"), "dos líneas")


class SaveEnvConfigTests(unittest.TestCase):
    def test_updates_removes_and_appends_keys_keeping_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("A=1\n# comentario\nB=2\n", encoding="utf-8")

            with mock.patch.object(config, "ENV_FILE", env_file):
                config.save_env_config({"A": "9", "B": None, "C": "x y"})

            self.assertEqual(env_file.read_text(encoding="utf-8"), "A=9\n# comentario\nC=x y\n")

    def test_creates_the_file_when_it_does_not_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            with mock.patch.object(config, "ENV_FILE", env_file):
                config.save_env_config({"TTS_RATE": "+10%"})

            self.assertEqual(env_file.read_text(encoding="utf-8"), "TTS_RATE=+10%\n")


if __name__ == "__main__":
    unittest.main()
