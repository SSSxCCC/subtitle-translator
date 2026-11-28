from contextlib import redirect_stderr
from io import StringIO
import json
import sys
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import qwen_translate


class TranslateBatchTests(unittest.TestCase):
    def call_translate_batch(self, response):
        with patch.object(qwen_translate, "request_json", return_value=response):
            return qwen_translate.translate_batch(
                "http://localhost",
                "en",
                "zh",
                [("1", "Who the hell are you?", None)],
            )

    def test_accepts_cues_array_when_translations_key_is_missing(self):
        response = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "cues": [
                                    {"id": "1", "text": "你到底是谁？"},
                                ]
                            },
                            ensure_ascii=False,
                        )
                    }
                }
            ]
        }

        self.assertEqual(
            self.call_translate_batch(response),
            {"1": "你到底是谁？"},
        )

    def test_rejects_cues_array_with_unexpected_ids(self):
        response = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "cues": [
                                    {"id": "2", "text": "你到底是谁？"},
                                ]
                            },
                            ensure_ascii=False,
                        )
                    }
                }
            ]
        }

        with self.assertRaisesRegex(ValueError, "unexpected or duplicate cue id"):
            self.call_translate_batch(response)


class RestoreTagsTests(unittest.TestCase):
    def test_drops_missing_line_break_without_aborting_or_splitting_text(self):
        _, tags = qwen_translate.encoded_text("aa\\Nbb", "1")

        text, warnings = qwen_translate.restore_tags("甲乙丙丁", tags)

        self.assertEqual(text, "甲乙丙丁")
        self.assertIn("dropped missing line-break marker", warnings)

    def test_restores_missing_style_marker(self):
        _, tags = qwen_translate.encoded_text(r"{\i1}ab{\i0}", "1")

        text, warnings = qwen_translate.restore_tags("甲乙丙丁", tags)

        self.assertIn(r"{\i1}", text)
        self.assertIn(r"{\i0}", text)
        self.assertTrue(any("restored missing format marker" in item for item in warnings))

    def test_removes_duplicate_and_unknown_markers(self):
        _, tags = qwen_translate.encoded_text("aa\\Nbb", "1")
        token = tags[0][0]
        text, warnings = qwen_translate.restore_tags(
            f"甲{token}乙{token}丙 __SUBTITLE_TAG_99_0__", tags
        )

        self.assertEqual(text.count("\\N"), 1)
        self.assertNotIn("__SUBTITLE_TAG_", text)
        self.assertTrue(any("duplicate format marker" in item for item in warnings))
        self.assertTrue(any("unknown format marker" in item for item in warnings))


class MainTranslationTests(unittest.TestCase):
    def test_warns_and_saves_when_translation_contains_corrupt_character(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "source.srt"
            destination = Path(directory) / "translated.srt"
            source.write_text(
                "1\n00:00:01,000 --> 00:00:02,000\nHello\n",
                encoding="utf-8",
            )
            stderr = StringIO()
            with (
                patch.object(
                    qwen_translate.sys,
                    "argv",
                    ["qwen_translate.py", str(source), str(destination)],
                ),
                patch.object(
                    qwen_translate,
                    "start_preferred_server",
                    return_value=(None, "http://localhost"),
                ),
                patch.object(qwen_translate, "await_server"),
                patch.object(
                    qwen_translate,
                    "translate_batch",
                    return_value={"1": "你好�"},
                ),
                redirect_stderr(stderr),
            ):
                qwen_translate.main()

            self.assertTrue(destination.is_file())
            self.assertIn(
                "contains a replacement or private-use character",
                stderr.getvalue(),
            )


if __name__ == "__main__":
    unittest.main()
