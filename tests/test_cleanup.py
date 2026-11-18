"""Tests de modules/cleanup.py (limpieza de assets/), sobre carpetas temporales."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from modules.cleanup import DAY, cleanup_old_files, human_size

# "Ahora" de los tests: queda por delante del reloj real, así cualquier archivo creado sin fijar su
# fecha (como un enlace simbólico) parece muy antiguo y habría que borrarlo si no se ignorara.
NOW = time.time() + 400 * DAY
HOUR = 3600.0


class CleanupTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.audio = self.root / "audio"
        self.output = self.root / "output"
        self.temp = self.root / "tmp"
        for folder in (self.audio, self.output, self.temp):
            folder.mkdir()

    def make(self, folder, name, days=0.0, hours=0.0, size=10):
        """Crea un archivo con esa antigüedad respecto a NOW."""
        path = folder / name
        path.write_bytes(b"x" * size)
        self.age(path, days, hours)
        return path

    @staticmethod
    def age(path, days=0.0, hours=0.0):
        moment = NOW - days * DAY - hours * HOUR
        os.utime(path, (moment, moment))

    def clean(self, days=14, output_days=0):
        return cleanup_old_files(self.audio, self.output, self.temp, days, output_days, now=NOW)


class AudioTests(CleanupTestCase):
    def test_old_audio_is_deleted_and_recent_audio_is_kept(self):
        old = self.make(self.audio, "vieja.mp3", days=15)
        recent = self.make(self.audio, "reciente.mp3", days=3)
        report = self.clean()
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        self.assertEqual(report.deleted, [old])

    def test_the_limit_is_the_given_number_of_days(self):
        self.make(self.audio, "a.mp3", days=6)
        self.make(self.audio, "b.mp3", days=8)
        self.clean(days=7)
        self.assertEqual([p.name for p in self.audio.iterdir()], ["a.mp3"])

    def test_extensions_are_matched_without_regard_to_case(self):
        path = self.make(self.audio, "VIEJA.MP3", days=30)
        self.clean()
        self.assertFalse(path.exists())

    def test_empty_audio_is_deleted_after_an_hour_but_not_before(self):
        stale = self.make(self.audio, "vacio_viejo.mp3", hours=2, size=0)
        fresh = self.make(self.audio, "vacio_nuevo.mp3", hours=0.2, size=0)
        self.clean()
        self.assertFalse(stale.exists())
        self.assertTrue(fresh.exists())  # podría estar generándose ahora mismo

    def test_orphan_moviepy_temp_audio_is_deleted_after_an_hour(self):
        stale = self.make(self.audio, "temp_audio_abc.m4a", hours=2)
        fresh = self.make(self.audio, "temp_audio_def.m4a", hours=0.5)
        self.clean()
        self.assertFalse(stale.exists())
        self.assertTrue(fresh.exists())

    def test_a_normal_audio_of_a_few_hours_is_kept(self):
        path = self.make(self.audio, "historia.mp3", hours=5)
        self.clean()
        self.assertTrue(path.exists())

    def test_other_files_and_folders_in_the_audio_folder_are_not_touched(self):
        notes = self.make(self.audio, "notas.txt", days=100)
        sub = self.audio / "sub"
        sub.mkdir()
        inner = self.make(sub, "dentro.mp3", days=100)
        self.age(sub, days=100)
        self.clean()
        self.assertTrue(notes.exists())
        self.assertTrue(inner.exists())


class OutputTests(CleanupTestCase):
    def test_final_videos_are_kept_by_default(self):
        single = self.make(self.output, "historia.mp4", days=200)
        part = self.make(self.output, "otra_part1.mp4", days=200)
        self.clean(output_days=0)
        self.assertTrue(single.exists())
        self.assertTrue(part.exists())

    def test_final_videos_older_than_output_days_are_deleted_when_enabled(self):
        old = self.make(self.output, "otra_part1.mp4", days=31)
        recent = self.make(self.output, "otra_part2.mp4", days=29)
        self.clean(output_days=30)
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())

    def test_only_mp4_videos_are_candidates(self):
        notes = self.make(self.output, "notas.txt", days=100)
        other = self.make(self.output, "historia.mov", days=100)
        self.clean(output_days=30)
        self.assertTrue(notes.exists())
        self.assertTrue(other.exists())

    def test_orphan_masters_follow_the_days_limit_not_output_days(self):
        old = self.make(self.output, "historia_master.mp4", days=20)
        recent = self.make(self.output, "otra_master.mp4", days=5)
        self.clean(days=14, output_days=0)
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())

    def test_masters_are_kept_while_they_are_newer_than_days_even_with_output_days(self):
        recent = self.make(self.output, "historia_master.mp4", days=5)
        self.clean(days=14, output_days=1)
        self.assertTrue(recent.exists())


class TempFolderTests(CleanupTestCase):
    def test_temp_entries_older_than_a_day_are_removed_including_folders(self):
        label_dir = self.temp / "label_abc"
        label_dir.mkdir()
        self.make(label_dir, "label_0.txt", days=2)
        self.age(label_dir, days=2)
        old_video = self.make(self.temp, "prueba_etiqueta.mp4", days=2)
        recent = self.make(self.temp, "reciente.mp4", hours=2)
        self.clean()
        self.assertFalse(label_dir.exists())
        self.assertFalse(old_video.exists())
        self.assertTrue(recent.exists())


class SwitchAndRobustnessTests(CleanupTestCase):
    def test_days_zero_or_negative_disables_everything(self):
        paths = [
            self.make(self.audio, "vieja.mp3", days=100),
            self.make(self.output, "historia_master.mp4", days=100),
            self.make(self.output, "historia.mp4", days=100),
            self.make(self.temp, "viejo.mp4", days=100),
        ]
        for days in (0, -3):
            with self.subTest(days=days):
                report = self.clean(days=days, output_days=5)
                self.assertEqual(report.deleted, [])
                self.assertTrue(all(p.exists() for p in paths))

    def test_missing_folders_do_not_fail(self):
        report = cleanup_old_files(
            self.root / "no_existe_a", self.root / "no_existe_b", self.root / "no_existe_c", 14, 30, now=NOW
        )
        self.assertEqual(report.deleted, [])
        self.assertEqual(report.errors, [])

    def test_symlinks_are_ignored(self):
        target = self.make(self.root, "fuera.mp3", days=100)
        link = self.audio / "enlace.mp3"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("este sistema no permite crear enlaces simbólicos")
        self.clean()
        self.assertTrue(os.path.lexists(link))
        self.assertTrue(target.exists())

    def test_a_file_that_cannot_be_deleted_is_reported_and_the_rest_continue(self):
        locked = self.make(self.audio, "a_abierto.mp3", days=30)
        other = self.make(self.audio, "b.mp3", days=30)
        original_unlink = Path.unlink

        def fake_unlink(path, *args, **kwargs):
            if path.name == "a_abierto.mp3":
                raise PermissionError("el archivo está en uso")
            return original_unlink(path, *args, **kwargs)

        with mock.patch.object(Path, "unlink", fake_unlink):
            report = self.clean()

        self.assertTrue(locked.exists())
        self.assertFalse(other.exists())
        self.assertEqual(len(report.errors), 1)
        self.assertIn("a_abierto.mp3", report.errors[0])
        self.assertEqual(report.deleted, [other])


class ReportTests(CleanupTestCase):
    def test_freed_bytes_count_files_and_folders(self):
        self.make(self.audio, "vieja.mp3", days=30, size=100)
        label_dir = self.temp / "label_abc"
        label_dir.mkdir()
        self.make(label_dir, "a.txt", days=2, size=50)
        self.make(label_dir, "b.txt", days=2, size=25)
        self.age(label_dir, days=2)
        report = self.clean()
        self.assertEqual(report.freed_bytes, 175)
        self.assertEqual(len(report.deleted), 2)

    def test_summary_text(self):
        self.assertEqual(self.clean().summary(), "Limpieza: no había nada que borrar.")
        self.make(self.audio, "vieja.mp3", days=30, size=2048)
        self.assertEqual(self.clean().summary(), "Limpieza: 1 archivo(s) borrado(s), 2.0 KB liberados.")

    def test_human_size(self):
        self.assertEqual(human_size(0), "0 B")
        self.assertEqual(human_size(1023), "1023 B")
        self.assertEqual(human_size(1536), "1.5 KB")
        self.assertEqual(human_size(5 * 1024 * 1024), "5.0 MB")
        self.assertEqual(human_size(3 * 1024 ** 3), "3.0 GB")


if __name__ == "__main__":
    unittest.main()
