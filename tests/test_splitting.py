import unittest

from modules.splitting import compute_split_ranges, part_label, part_title_lines, sentence_end_times


class SentenceEndTimesTests(unittest.TestCase):
    def test_detects_sentence_ends_and_ignores_the_rest(self):
        words = [
            {"word": " Hola", "start": 0.0, "end": 0.4},
            {"word": " mundo.", "start": 0.4, "end": 0.9},
            {"word": " ¿Qué", "start": 1.0, "end": 1.2},
            {"word": " tal?", "start": 1.2, "end": 1.6},
        ]
        self.assertEqual(sentence_end_times(words), [0.9, 1.6])

    def test_closing_quotes_and_ellipsis_count(self):
        words = [
            {"word": 'dijo "no."', "start": 0, "end": 2.0},
            {"word": "bueno…", "start": 2, "end": 3.0},
            {"word": "(sí!)", "start": 3, "end": 4.0},
        ]
        self.assertEqual(sentence_end_times(words), [2.0, 3.0, 4.0])

    def test_missing_fields_are_skipped_and_clamped(self):
        words = [
            {"word": "uno.", "start": 0, "end": None},
            {"word": "", "start": 0, "end": 1},
            {"word": "dos.", "start": 1, "end": 99.0},
        ]
        self.assertEqual(sentence_end_times(words, total_duration=10), [10.0])


class ComputeSplitRangesTests(unittest.TestCase):
    def assert_valid(self, ranges, total, part_min=45.0, part_max=90.0):
        """Tramos contiguos que cubren todo el vídeo y respetan los límites de cada parte."""
        self.assertAlmostEqual(ranges[0][0], 0.0)
        self.assertAlmostEqual(ranges[-1][1], total)
        for (_, end), (next_start, _) in zip(ranges, ranges[1:]):
            self.assertAlmostEqual(end, next_start)
        for start, end in ranges:
            self.assertGreaterEqual(end - start, part_min - 1e-9)
            self.assertLessEqual(end - start, part_max + 1e-9)

    # --- Regla 1: vídeos cortos se suben enteros ---
    def test_video_up_to_single_max_is_not_split(self):
        for total in (20.0, 59.9, 89.0, 90.0):
            with self.subTest(total=total):
                self.assertEqual(compute_split_ranges(total, [30.0]), [(0.0, total)])

    # --- Reglas 2 y 3: partes de 45 a 90 s ---
    def test_just_over_the_limit_makes_two_parts_of_at_least_45(self):
        ranges = compute_split_ranges(91.0, [])
        self.assertEqual(len(ranges), 2)
        self.assert_valid(ranges, 91.0)

    def test_147_seconds_makes_two_balanced_parts(self):
        ranges = compute_split_ranges(147.2, [])
        self.assertEqual(len(ranges), 2)
        self.assert_valid(ranges, 147.2)
        self.assertAlmostEqual(ranges[0][1], 73.6)

    def test_boundaries_between_two_and_three_parts(self):
        self.assertEqual(len(compute_split_ranges(180.0, [])), 2)
        three = compute_split_ranges(181.0, [])
        self.assertEqual(len(three), 3)
        self.assert_valid(three, 181.0)

    def test_every_duration_respects_the_limits(self):
        total = 90.1
        while total < 420:
            with self.subTest(total=round(total, 1)):
                ends = [float(t) for t in range(4, int(total), 6)]
                for sentence_ends in ([], ends):
                    self.assert_valid(compute_split_ranges(total, sentence_ends), total)
            total += 0.7

    # --- Regla 4: cortes al final de frase ---
    def test_cut_snaps_to_the_sentence_end_closest_to_the_balanced_point(self):
        # Punto equilibrado: 73,6 s. Final de frase más cercano: 71 (+0,15)
        ranges = compute_split_ranges(147.2, [20.0, 50.0, 71.0, 80.0, 120.0])
        self.assertAlmostEqual(ranges[0][1], 71.0 + 0.15)

    def test_sentence_ends_that_break_the_limits_are_ignored(self):
        # Un final de frase a los 10 s dejaría una parte de menos de 45 s
        ranges = compute_split_ranges(120.0, [10.0, 112.0])
        self.assertAlmostEqual(ranges[0][1], 60.0)
        self.assert_valid(ranges, 120.0)

    def test_padding_never_pushes_a_cut_past_the_limit(self):
        # 89,95 + 0,15 supera los 90 s: ese final no vale
        ranges = compute_split_ranges(160.0, [89.95])
        self.assert_valid(ranges, 160.0)
        self.assertLessEqual(ranges[0][1], 90.0 + 1e-9)

    # --- Parámetros personalizados ---
    def test_custom_limits(self):
        ranges = compute_split_ranges(130.0, [], single_max=60, part_min=30, part_max=60)
        self.assertEqual(len(ranges), 3)
        self.assert_valid(ranges, 130.0, part_min=30, part_max=60)

    def test_incompatible_limits_are_relaxed_instead_of_failing(self):
        # Con part_min=60 y part_max=70 no cabe un vídeo de 75 s en 2 partes
        ranges = compute_split_ranges(75.0, [], single_max=60, part_min=60, part_max=70)
        self.assertEqual(len(ranges), 2)
        self.assertAlmostEqual(ranges[0][0], 0.0)
        self.assertAlmostEqual(ranges[-1][1], 75.0)
        self.assertAlmostEqual(ranges[0][1], ranges[1][0])


class PartLabelTests(unittest.TestCase):
    def test_label(self):
        self.assertEqual(part_label(2, 3), "Parte 2/3")


class PartTitleLinesTests(unittest.TestCase):
    def test_short_title_is_a_single_line(self):
        self.assertEqual(part_title_lines("Mi novio me engaña"), ["Mi novio me engaña"])

    def test_longer_title_is_wrapped_on_word_boundaries(self):
        self.assertEqual(
            part_title_lines("Mi novio me engaña con mi madre"),
            ["Mi novio me engaña con mi", "madre"],
        )

    def test_very_long_title_is_cut_with_an_ellipsis(self):
        lines = part_title_lines("palabra " * 40)
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[-1].endswith("…"))
        self.assertTrue(all(len(line) <= 28 for line in lines))

    def test_emojis_and_markdown_are_removed(self):
        self.assertEqual(part_title_lines("**Mi título** 😀"), ["Mi título"])

    def test_quotes_colons_and_percentages_are_kept(self):
        self.assertEqual(part_title_lines("Sí: 100% real's"), ["Sí: 100% real's"])

    def test_empty_or_missing_title_gives_no_lines(self):
        self.assertEqual(part_title_lines(""), [])
        self.assertEqual(part_title_lines(None), [])
        self.assertEqual(part_title_lines("😀💀"), [])

    def test_custom_width_and_lines(self):
        lines = part_title_lines("uno dos tres cuatro cinco seis", width=10, max_lines=2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(len(line) <= 10 for line in lines))


if __name__ == "__main__":
    unittest.main()
