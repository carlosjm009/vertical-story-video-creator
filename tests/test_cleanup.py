"""Tests de modules/cleanup.py (archivo de lo usado en assets/usadas/), sobre carpetas temporales."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from modules.cleanup import (
    DAY,
    archive_used_files,
    empty_used_folder,
    human_size,
    list_final_videos,
    mark_outputs_as_used,
    used_breakdown,
    used_summary,
)

# "Ahora" de los tests: queda por delante del reloj real, así cualquier archivo creado sin fijar su
# fecha (como un enlace simbólico) parece muy antiguo y se movería si no se ignorara.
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
        self.used = self.root / "usadas"
        for folder in (self.audio, self.output, self.temp):
            folder.mkdir()

    def make(self, folder, name, days=0.0, hours=0.0, size=10):
        """Crea un archivo con esa antigüedad respecto a NOW."""
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
        self.age(path, days, hours)
        return path

    @staticmethod
    def age(path, days=0.0, hours=0.0):
        moment = NOW - days * DAY - hours * HOUR
        os.utime(path, (moment, moment))

    def archive(self):
        return archive_used_files(self.audio, self.output, self.temp, self.used, now=NOW)


class AudioTests(CleanupTestCase):
    def test_audios_are_moved_not_deleted(self):
        path = self.make(self.audio, "historia.mp3", size=123)
        report = self.archive()
        self.assertFalse(path.exists())
        moved = self.used / "audio" / "historia.mp3"
        self.assertTrue(moved.exists())
        self.assertEqual(moved.stat().st_size, 123)
        self.assertEqual(report.moved, [moved])

    def test_recent_audios_are_moved_too_because_the_cycle_has_finished(self):
        path = self.make(self.audio, "reciente.mp3", hours=0.1)
        self.archive()
        self.assertFalse(path.exists())

    def test_every_audio_extension_is_moved_without_regard_to_case(self):
        for name in ("a.mp3", "b.M4A", "c.WAV", "temp_audio_x.m4a"):
            self.make(self.audio, name)
        self.archive()
        self.assertEqual(list(self.audio.iterdir()), [])
        self.assertEqual(len(list((self.used / "audio").iterdir())), 4)

    def test_empty_audios_of_cancelled_cycles_are_moved_too(self):
        self.make(self.audio, "vacio.mp3", size=0)
        self.archive()
        self.assertTrue((self.used / "audio" / "vacio.mp3").exists())

    def test_other_files_and_folders_in_the_audio_folder_are_not_touched(self):
        notes = self.make(self.audio, "notas.txt", days=100)
        inner = self.make(self.audio / "sub", "dentro.mp3", days=100)
        self.archive()
        self.assertTrue(notes.exists())
        self.assertTrue(inner.exists())

    def test_a_name_that_already_exists_in_usadas_is_not_overwritten(self):
        first = self.make(self.audio, "historia.mp3", size=1)
        self.archive()
        second = self.make(self.audio, "historia.mp3", size=2)
        self.archive()
        self.assertFalse(first.exists())
        self.assertFalse(second.exists())
        sizes = sorted(p.stat().st_size for p in (self.used / "audio").iterdir())
        self.assertEqual(sizes, [1, 2])
        self.assertTrue((self.used / "audio" / "historia_1.mp3").exists())


class OutputTests(CleanupTestCase):
    def test_final_videos_are_never_moved_automatically(self):
        single = self.make(self.output, "historia.mp4", days=200)
        part = self.make(self.output, "otra_part1.mp4", days=200)
        self.archive()
        self.assertTrue(single.exists())
        self.assertTrue(part.exists())

    def test_old_masters_are_moved_and_recent_ones_are_kept(self):
        old = self.make(self.output, "historia_master.mp4", days=2)
        recent = self.make(self.output, "otra_master.mp4", hours=5)
        self.archive()
        self.assertFalse(old.exists())
        self.assertTrue((self.used / "maestros" / "historia_master.mp4").exists())
        self.assertTrue(recent.exists())

    def test_non_video_files_in_output_are_not_touched(self):
        notes = self.make(self.output, "notas_master.txt", days=100)
        self.archive()
        self.assertTrue(notes.exists())


class TempFolderTests(CleanupTestCase):
    def test_temp_entries_older_than_a_day_are_moved_including_folders(self):
        label_dir = self.temp / "label_abc"
        self.make(label_dir, "label_0.txt", days=2)
        self.age(label_dir, days=2)
        old_video = self.make(self.temp, "prueba_etiqueta.mp4", days=2)
        recent = self.make(self.temp, "reciente.mp4", hours=2)
        self.archive()
        self.assertFalse(label_dir.exists())
        self.assertFalse(old_video.exists())
        self.assertTrue(recent.exists())
        self.assertTrue((self.used / "temporales" / "label_abc" / "label_0.txt").exists())
        self.assertTrue((self.used / "temporales" / "prueba_etiqueta.mp4").exists())


class RobustnessTests(CleanupTestCase):
    def test_nothing_is_ever_deleted_by_archiving(self):
        self.make(self.audio, "a.mp3", days=100, size=7)
        self.make(self.output, "x_master.mp4", days=100, size=9)
        self.make(self.temp, "t.mp4", days=100, size=11)
        self.archive()
        total = sum(p.stat().st_size for p in self.used.rglob("*") if p.is_file())
        self.assertEqual(total, 7 + 9 + 11)

    def test_missing_folders_do_not_fail(self):
        report = archive_used_files(
            self.root / "no_existe_a", self.root / "no_existe_b", self.root / "no_existe_c", self.used, now=NOW
        )
        self.assertEqual(report.moved, [])
        self.assertEqual(report.errors, [])
        self.assertFalse(self.used.exists())

    def test_usadas_is_only_created_when_something_is_moved(self):
        self.archive()
        self.assertFalse(self.used.exists())

    def test_symlinks_are_ignored(self):
        target = self.make(self.root, "fuera.mp3", days=100)
        link = self.audio / "enlace.mp3"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("este sistema no permite crear enlaces simbólicos")
        self.archive()
        self.assertTrue(os.path.lexists(link))
        self.assertTrue(target.exists())

    def test_a_file_that_cannot_be_moved_is_reported_and_the_rest_continue(self):
        locked = self.make(self.audio, "a_abierto.mp3")
        other = self.make(self.audio, "b.mp3")
        original_move = __import__("shutil").move

        def fake_move(src, dst, *args, **kwargs):
            if Path(src).name == "a_abierto.mp3":
                raise PermissionError("el archivo está en uso")
            return original_move(src, dst, *args, **kwargs)

        with mock.patch("modules.cleanup.shutil.move", fake_move):
            report = self.archive()

        self.assertTrue(locked.exists())
        self.assertFalse(other.exists())
        self.assertEqual(len(report.errors), 1)
        self.assertIn("a_abierto.mp3", report.errors[0])
        self.assertEqual(report.moved, [self.used / "audio" / "b.mp3"])


class MarkOutputsTests(CleanupTestCase):
    def test_marked_videos_go_to_usadas_videos(self):
        a = self.make(self.output, "historia_part1.mp4", size=5)
        b = self.make(self.output, "historia_part2.mp4", size=6)
        keep = self.make(self.output, "otra.mp4")
        report = mark_outputs_as_used([a, b], self.output, self.used)
        self.assertEqual(report.errors, [])
        self.assertEqual(len(report.moved), 2)
        self.assertEqual(report.moved_bytes, 11)
        self.assertFalse(a.exists())
        self.assertFalse(b.exists())
        self.assertTrue(keep.exists())
        self.assertTrue((self.used / "videos" / "historia_part1.mp4").exists())

    def test_files_outside_output_or_not_mp4_are_rejected(self):
        outside = self.make(self.root, "fuera.mp4")
        notes = self.make(self.output, "notas.txt")
        missing = self.output / "no_existe.mp4"
        report = mark_outputs_as_used([outside, notes, missing], self.output, self.used)
        self.assertEqual(report.moved, [])
        self.assertEqual(len(report.errors), 3)
        self.assertTrue(outside.exists())
        self.assertTrue(notes.exists())

    def test_list_final_videos_skips_masters_and_other_files(self):
        self.make(self.output, "b.mp4")
        self.make(self.output, "A.mp4")
        self.make(self.output, "x_master.mp4")
        self.make(self.output, "notas.txt")
        self.assertEqual([p.name for p in list_final_videos(self.output)], ["A.mp4", "b.mp4"])
        self.assertEqual(list_final_videos(self.root / "no_existe"), [])


class UsedFolderTests(CleanupTestCase):
    def fill_used(self):
        self.make(self.used / "audio", "a.mp3", size=100)
        self.make(self.used / "audio", "b.mp3", size=50)
        self.make(self.used / "videos", "v.mp4", size=1000)
        self.make(self.used / "temporales" / "label_abc", "l.txt", size=25)

    def test_used_summary_counts_files_recursively(self):
        self.fill_used()
        summary = used_summary(self.used)
        self.assertEqual(summary.files, 4)
        self.assertEqual(summary.size, 1175)

    def test_used_summary_of_a_missing_folder_is_empty(self):
        summary = used_summary(self.root / "no_existe")
        self.assertEqual((summary.files, summary.size), (0, 0))

    def test_used_breakdown_lists_only_non_empty_subfolders_in_order(self):
        self.fill_used()
        breakdown = used_breakdown(self.used)
        self.assertEqual([label for label, _ in breakdown], ["audios", "temporales", "vídeos subidos"])
        self.assertEqual([(s.files, s.size) for _, s in breakdown], [(2, 150), (1, 25), (1, 1000)])

    def test_empty_used_folder_deletes_everything_and_keeps_the_folder(self):
        self.fill_used()
        report = empty_used_folder(self.used)
        self.assertEqual(len(report.deleted), 4)
        self.assertEqual(report.freed_bytes, 1175)
        self.assertEqual(report.errors, [])
        self.assertTrue(self.used.is_dir())
        self.assertEqual(list(self.used.iterdir()), [])

    def test_empty_used_folder_never_touches_other_folders(self):
        self.fill_used()
        keep_audio = self.make(self.audio, "pendiente.mp3")
        keep_video = self.make(self.output, "final.mp4")
        empty_used_folder(self.used)
        self.assertTrue(keep_audio.exists())
        self.assertTrue(keep_video.exists())

    def test_empty_used_folder_refuses_a_folder_not_called_usadas(self):
        self.make(self.output, "final.mp4")
        with self.assertRaises(ValueError):
            empty_used_folder(self.output)
        self.assertTrue((self.output / "final.mp4").exists())

    def test_empty_used_folder_on_a_missing_folder_does_nothing(self):
        report = empty_used_folder(self.used)
        self.assertEqual(report.deleted, [])
        self.assertEqual(report.errors, [])

    def test_a_file_that_cannot_be_deleted_is_reported_and_the_rest_continue(self):
        self.fill_used()
        original_unlink = Path.unlink

        def fake_unlink(path, *args, **kwargs):
            if path.name == "a.mp3":
                raise PermissionError("el archivo está en uso")
            return original_unlink(path, *args, **kwargs)

        with mock.patch.object(Path, "unlink", fake_unlink):
            report = empty_used_folder(self.used)

        self.assertTrue((self.used / "audio" / "a.mp3").exists())
        self.assertEqual(len(report.deleted), 3)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("a.mp3", report.errors[0])


class ReportTests(CleanupTestCase):
    def test_moved_bytes_count_files_and_folders(self):
        self.make(self.audio, "vieja.mp3", size=100)
        label_dir = self.temp / "label_abc"
        self.make(label_dir, "a.txt", days=2, size=50)
        self.make(label_dir, "b.txt", days=2, size=25)
        self.age(label_dir, days=2)
        report = self.archive()
        self.assertEqual(report.moved_bytes, 175)
        self.assertEqual(len(report.moved), 2)

    def test_summary_texts(self):
        self.assertEqual(self.archive().summary(), "No había nada que mover a usadas.")
        self.make(self.audio, "vieja.mp3", size=2048)
        self.assertEqual(self.archive().summary(), "1 archivo(s) movido(s) a usadas (2.0 KB).")
        self.assertEqual(empty_used_folder(self.used).summary(), "1 archivo(s) borrado(s), 2.0 KB liberados.")
        self.assertEqual(empty_used_folder(self.used).summary(), "No había nada que borrar.")

    def test_human_size(self):
        self.assertEqual(human_size(0), "0 B")
        self.assertEqual(human_size(1023), "1023 B")
        self.assertEqual(human_size(1536), "1.5 KB")
        self.assertEqual(human_size(5 * 1024 * 1024), "5.0 MB")
        self.assertEqual(human_size(3 * 1024 ** 3), "3.0 GB")


if __name__ == "__main__":
    unittest.main()
