import json
import sys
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


if __name__ == "__main__":
    unittest.main()
