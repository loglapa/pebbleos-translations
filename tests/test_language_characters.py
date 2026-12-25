# SPDX-License-Identifier: Apache-2.0
import tempfile
import unittest
from pathlib import Path

import polib
from generate_codepoint_requirements import generate_codepoint_requirements
from language_characters import language_characters


class LanguageCharactersTest(unittest.TestCase):
    def requirements(self, language, text="", required=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.po"
            po = polib.POFile()
            po.metadata["Language"] = "fr"
            po.append(polib.POEntry(msgid="text", msgstr=text))
            po.save(str(path))
            if required is not None:
                (path.parent / "required_characters.txt").write_text(
                    required, encoding="utf-8"
                )
            return generate_codepoint_requirements(path, language=language)

    def test_optional_list_merges_literal_characters_before_filtering(self):
        original = self.requirements("en", "漢")
        self.assertEqual(original, self.requirements("en", "漢", "  # 字\n\n"))
        result = self.requirements("en", "漢", "\ufeff# 字\n\n漢A℃℃【】\n🙂\ufe0f→\n")
        expected = set(original["codepoints"]) | set(map(ord, "℃【】🙂→"))
        self.assertEqual(result["codepoints"], sorted(expected))
        literal = self.requirements("xx-Unknown", required="℃°C")
        self.assertEqual(literal["codepoints"], sorted(map(ord, "℃°C")))

    def test_only_explicit_spaces_survive_nonprintable_filtering(self):
        result = self.requirements(
            "xx-Unknown", "\u2002", "\u3000\n \t\u00a0\x00\x7f\n\u3000# ignored"
        )
        self.assertEqual(result["codepoints"], [0x20, 0xA0, 0x3000])

    def test_explicit_private_use_characters_survive_filtering(self):
        result = self.requirements("xx-Unknown", required="\ue000\ue000")
        self.assertEqual(result["codepoints"], [0xE000])

    def test_explicit_symbols_without_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "required_characters.txt").write_text("🙂→", encoding="utf-8")
            result = generate_codepoint_requirements(None, locale_dir=temp)
            self.assertEqual(result["codepoints"], sorted(map(ord, "🙂→")))

    def test_required_letters_get_shaping_forms(self):
        result = self.requirements("en", required="ب")
        self.assertIn(0xFE91, result["codepoints"])

    def test_selected_language_overrides_header_and_covers_untranslated_letters(self):
        result = self.requirements("he", "ש")
        self.assertEqual(result["baseline_locale"], "he")
        self.assertTrue(
            set(map(ord, "אבגדהוזחטיכךלמםנןסעפףצץקרשת")) <= set(result["codepoints"])
        )

    def test_regions_scripts_and_english_with_extra_glyphs(self):
        self.assertEqual(language_characters("he_IL")[1], language_characters("he")[1])
        self.assertEqual(language_characters("en_IL")[1], language_characters("en")[1])
        self.assertIn(ord("č"), language_characters("sr_Latn_RS")[1])
        self.assertNotIn(ord("ч"), language_characters("sr_Latn_RS")[1])
        self.assertIn(ord("Ж"), language_characters("ru")[1])

    def test_extra_text_shaping_and_emoji(self):
        result = set(self.requirements("ar", "漢🙂")["codepoints"])
        self.assertIn(ord("漢"), result)
        self.assertIn(0xFE91, result)  # Arabic beh initial form.
        self.assertNotIn(ord("🙂"), result)

    def test_unknown_language_reports_no_baseline(self):
        result = self.requirements("xx-Unknown", "Ä")
        self.assertIsNone(result["baseline_locale"])
        self.assertIn(ord("Ä"), result["codepoints"])

    def test_emoji_presentation_selectors_do_not_require_glyphs(self):
        result = set(self.requirements("fr", "❤\ufe0e❤\ufe0f漢\ufe0d")["codepoints"])
        self.assertNotIn(0xFE0E, result)
        self.assertNotIn(0xFE0F, result)
        self.assertIn(ord("漢"), result)
        # Other combining marks are not silently waived.
        self.assertIn(0xFE0D, result)
