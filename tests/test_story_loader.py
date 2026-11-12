"""Tests de modules/story_loader.py: elegir la siguiente historia, leerla y archivarla.

Las carpetas y el historial se redirigen a un directorio temporal: no se toca data/.
"""

import json
import logging
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from modules import story_loader
from modules.text_utils import MAX_TITLE_CHARS


class StoryLoaderTestCase(unittest.TestCase):
    """Base: redirige las carpetas y el historial de story_loader a un directorio temporal."""

    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.stories = root / "stories"
        self.used = self.stories / "usadas"
        self.history = root / "story_history.json"
        self.stories.mkdir()

        for name, value in (
            ("STORIES_DIR", self.stories),
            ("USED_STORIES_DIR", self.used),
            ("STORY_HISTORY_FILE", self.history),
        ):
            patcher = mock.patch.object(story_loader, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write_story(self, name, text, encoding="utf-8"):
        path = self.stories / name
        path.write_bytes(text.encode(encoding))  # bytes: sin traducción de saltos de línea
        return path

    def read_history(self):
        return json.loads(self.history.read_text(encoding="utf-8"))


class GetNextStoryTests(StoryLoaderTestCase):
    def test_returns_none_when_folder_is_empty(self):
        self.assertIsNone(story_loader.get_next_story())

    def test_picks_first_file_alphabetically_ignoring_case(self):
        self.write_story("b_segunda.txt", "Segunda\n\nCuerpo B.")
        self.write_story("A_primera.txt", "Primera\n\nCuerpo A.")
        self.write_story("c_tercera.txt", "Tercera\n\nCuerpo C.")
        story = story_loader.get_next_story()
        self.assertEqual(story["id"], "A_primera")
        self.assertEqual(story["title"], "Primera")

    def test_story_with_title_narrates_title_and_body(self):
        path = self.write_story("historia.txt", "Mi título\n\nCuerpo de la historia.")
        story = story_loader.get_next_story()
        self.assertEqual(story["id"], "historia")
        self.assertEqual(story["title"], "Mi título")
        self.assertEqual(story["body"], "Cuerpo de la historia.")
        self.assertFalse(story["title_generated"])
        self.assertEqual(story["texto_completo"], "Mi título. Cuerpo de la historia.")
        self.assertEqual(story["length"], len(story["texto_completo"]))
        self.assertEqual(story["source_file"], str(path))

    def test_long_first_line_uses_filename_as_title_and_does_not_narrate_it(self):
        long_line = "a" * (MAX_TITLE_CHARS + 1)
        raw = f"{long_line}\nSegundo párrafo."
        self.write_story("historia_01.txt", raw)
        story = story_loader.get_next_story()
        self.assertEqual(story["title"], "Historia 01")
        self.assertTrue(story["title_generated"])
        self.assertEqual(story["texto_completo"], raw)
        self.assertNotIn("Historia 01", story["texto_completo"])

    def test_single_line_file_has_generated_title(self):
        self.write_story("historia_01.txt", "Solo una línea.")
        story = story_loader.get_next_story()
        self.assertEqual(story["title"], "Historia 01")
        self.assertTrue(story["title_generated"])
        self.assertEqual(story["texto_completo"], "Solo una línea.")

    def test_empty_file_is_skipped_in_favour_of_the_next_one(self):
        self.write_story("a_vacia.txt", "   \n")
        self.write_story("b_ok.txt", "Título\n\nCuerpo.")
        story = story_loader.get_next_story()
        self.assertEqual(story["id"], "b_ok")

    def test_returns_none_when_the_only_file_is_empty(self):
        self.write_story("vacia.txt", "")
        self.assertIsNone(story_loader.get_next_story())

    def test_reads_windows_1252_files(self):
        self.write_story("antigua.txt", "Título\n\nHabía una vez, mañana.", encoding="cp1252")
        story = story_loader.get_next_story()
        self.assertEqual(story["title"], "Título")
        self.assertEqual(story["body"], "Había una vez, mañana.")

    def test_reads_utf8_with_bom_without_leaving_the_bom_in_the_title(self):
        path = self.stories / "bom.txt"
        path.write_bytes(b"\xef\xbb\xbf" + "Título\n\nCuerpo.".encode("utf-8"))
        story = story_loader.get_next_story()
        self.assertEqual(story["title"], "Título")

    def test_ignores_other_extensions_and_files_in_subfolders(self):
        self.write_story("notas.md", "Esto no es una historia")
        self.used.mkdir()
        (self.used / "ya_usada.txt").write_bytes("Título\n\nCuerpo.".encode("utf-8"))
        self.assertIsNone(story_loader.get_next_story())


class MarkStoryAsUsedTests(StoryLoaderTestCase):
    def test_moves_the_file_to_used_and_logs_the_history(self):
        path = self.write_story("historia.txt", "Mi título\n\nCuerpo.")
        destination = story_loader.mark_story_as_used("historia", "Mi título", path)

        self.assertEqual(destination, self.used / "historia.txt")
        self.assertFalse(path.exists())
        self.assertTrue(destination.exists())

        history = self.read_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["id"], "historia")
        self.assertEqual(history[0]["title"], "Mi título")
        self.assertEqual(history[0]["status"], "used")
        self.assertEqual(history[0]["source_file"], str(path))

    def test_does_not_overwrite_a_file_with_the_same_name_in_used(self):
        self.used.mkdir()
        old = self.used / "historia.txt"
        old.write_bytes(b"vieja")
        path = self.write_story("historia.txt", "nueva")

        destination = story_loader.mark_story_as_used("historia", "Historia", path)

        self.assertNotEqual(destination, old)
        self.assertTrue(destination.name.startswith("historia_"))
        self.assertTrue(destination.name.endswith(".txt"))
        self.assertEqual(old.read_bytes(), b"vieja")
        self.assertEqual(destination.read_bytes(), b"nueva")

    def test_missing_source_returns_none_but_still_logs_the_history(self):
        destination = story_loader.mark_story_as_used("fantasma", "Fantasma")
        self.assertIsNone(destination)
        history = self.read_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["id"], "fantasma")
        self.assertEqual(history[0]["source_file"], str(self.stories / "fantasma.txt"))


class LogStoryUsageTests(StoryLoaderTestCase):
    def test_history_accumulates_and_recovers_from_a_corrupt_file(self):
        self.history.write_text("{ roto", encoding="utf-8")

        story_loader.log_story_usage("a", "A")
        self.assertEqual([entry["id"] for entry in self.read_history()], ["a"])

        story_loader.log_story_usage("b", "B", "b.txt")
        history = self.read_history()
        self.assertEqual([entry["id"] for entry in history], ["a", "b"])
        self.assertIsNone(history[0]["source_file"])
        self.assertEqual(history[1]["source_file"], "b.txt")


if __name__ == "__main__":
    unittest.main()
