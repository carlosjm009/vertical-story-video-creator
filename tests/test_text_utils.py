import unittest

from modules.text_utils import (
    MAX_TITLE_CHARS,
    clean_text_for_tts,
    split_title_and_body,
    title_from_filename,
)


class CleanTextForTtsTests(unittest.TestCase):
    def test_removes_trailing_emoji(self):
        self.assertEqual(clean_text_for_tts("Ja, ja, ja. 💀"), "Ja, ja, ja.")

    def test_emoji_in_the_middle_does_not_leave_space_before_punctuation(self):
        self.assertEqual(clean_text_for_tts("Hola 😀, qué tal"), "Hola, qué tal")

    def test_zwj_sequences_flags_and_variation_selectors(self):
        self.assertEqual(clean_text_for_tts("Familia 👨‍👩‍👧 y bandera 🇪🇸 ❤️ fin"), "Familia y bandera fin")

    def test_keeps_spanish_text_and_punctuation(self):
        text = "¿Qué haría el niño? ¡Increíble… sí! — dijo «ella»"
        self.assertEqual(clean_text_for_tts(text), text)

    def test_keeps_paragraph_breaks_but_collapses_extra_blank_lines(self):
        self.assertEqual(clean_text_for_tts("uno 😀\n\n\n\ndos"), "uno\n\ndos")

    def test_only_emojis_gives_empty_string(self):
        self.assertEqual(clean_text_for_tts("💀💀 😀"), "")

    def test_removes_bullet_and_bold_from_a_part_title(self):
        self.assertEqual(
            clean_text_for_tts("- **Parte 2:** Me trataron como a una inútil"),
            "Parte 2: Me trataron como a una inútil",
        )

    def test_removes_heading_marks(self):
        self.assertEqual(clean_text_for_tts("# Mi título\nTexto"), "Mi título\nTexto")

    def test_removes_bold_and_italic(self):
        self.assertEqual(clean_text_for_tts("Dijo *nunca* más"), "Dijo nunca más")
        self.assertEqual(clean_text_for_tts("Dijo **nunca** y *jamás* más"), "Dijo nunca y jamás más")

    def test_italic_inside_bold(self):
        self.assertEqual(clean_text_for_tts("**negrita *cursiva* fin**"), "negrita cursiva fin")

    def test_keeps_only_the_text_of_a_link(self):
        self.assertEqual(clean_text_for_tts("Mira [esto](https://x.com/a) ya"), "Mira esto ya")

    def test_removes_quote_and_list_markers(self):
        self.assertEqual(clean_text_for_tts("> cita\n* uno\n+ dos"), "cita\nuno\ndos")

    def test_removes_horizontal_rules(self):
        self.assertEqual(clean_text_for_tts("uno\n---\ndos"), "uno\n\ndos")

    def test_removes_backticks(self):
        self.assertEqual(clean_text_for_tts("usa `código` aquí"), "usa código aquí")

    def test_keeps_censoring_asterisks(self):
        text = "qué f*ck y s*it pasa"
        self.assertEqual(clean_text_for_tts(text), text)


class SplitTitleAndBodyTests(unittest.TestCase):
    def test_title_then_blank_line_then_body(self):
        title, body, generated = split_title_and_body("Mi título\n\nPrimer párrafo.\nSegundo.", "Archivo")
        self.assertEqual((title, body, generated), ("Mi título", "Primer párrafo.\nSegundo.", False))

    def test_title_without_blank_line(self):
        title, body, generated = split_title_and_body("Mi título\nCuerpo aquí.", "Archivo")
        self.assertEqual((title, body, generated), ("Mi título", "Cuerpo aquí.", False))

    def test_long_first_line_is_not_a_title(self):
        long_line = "Yo (38 años) y mi marido llevamos 16 años casados. " * 5
        raw = f"{long_line}\nSegundo párrafo de la historia."
        title, body, generated = split_title_and_body(raw, "Infedelidad")
        self.assertTrue(len(long_line.strip()) > MAX_TITLE_CHARS)
        self.assertEqual(title, "Infedelidad")
        self.assertTrue(generated)
        self.assertTrue(body.startswith("Yo (38 años)"))
        self.assertIn("Segundo párrafo", body)

    def test_file_with_a_single_line_has_generated_title(self):
        title, body, generated = split_title_and_body("Solo hay una línea.", "Historia 01")
        self.assertEqual((title, body, generated), ("Historia 01", "Solo hay una línea.", True))

    def test_markdown_marks_are_removed_from_the_title(self):
        title, body, generated = split_title_and_body(
            "- **Parte 2:** Me trataron como a una inútil\n\nCuerpo aquí.", "Archivo"
        )
        self.assertEqual((title, body, generated), ("Parte 2: Me trataron como a una inútil", "Cuerpo aquí.", False))

    def test_heading_mark_is_removed_from_the_title(self):
        title, body, generated = split_title_and_body("# Mi título\n\nCuerpo.", "Archivo")
        self.assertEqual((title, body, generated), ("Mi título", "Cuerpo.", False))

    def test_title_that_is_only_markdown_counts_as_no_title(self):
        title, body, generated = split_title_and_body("---\nCuerpo aquí.", "Archivo")
        self.assertEqual((title, body, generated), ("Archivo", "---\nCuerpo aquí.", True))

    def test_emojis_are_kept_in_the_title(self):
        title, _, _ = split_title_and_body("Mi título 😀\n\nCuerpo.", "Archivo")
        self.assertEqual(title, "Mi título 😀")

    def test_empty_text_raises(self):
        with self.assertRaises(ValueError):
            split_title_and_body("   \n  ", "Archivo")


class TitleFromFilenameTests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(title_from_filename("historia_01"), "Historia 01")
        self.assertEqual(title_from_filename("infedelidad"), "Infedelidad")
        self.assertEqual(title_from_filename("mi-historia parte 2"), "Mi historia parte 2")
        self.assertEqual(title_from_filename("___"), "Historia")


if __name__ == "__main__":
    unittest.main()
