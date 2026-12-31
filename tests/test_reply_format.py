"""Offline checks for fenced code and route submissions."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import run_agent as runner
from reply_format import EXAMPLE, parse_reply, with_example, ORIGINAL


class ReplyTests(unittest.TestCase):
    def test_languages(self):
        for tag in ("", "py", "python", "python3", "Python", " python "):
            with self.subTest(tag=tag), patch.object(
                runner, "run", return_value="ran"
            ) as run:
                msg = f"```{tag}\r\nimport json\r\nprint(42)\r\n```"
                self.assertEqual(
                    runner.handle(Path("."), msg, "white_star_emperor"), (None, "ran")
                )
                run.assert_called_once()

    def test_tagged_compatibility(self):
        msg = "试算\n" + EXAMPLE + "\n" + EXAMPLE
        self.assertEqual(parse_reply(msg, file_case=True), ("code", "print(1 + 1)"))

    def test_routes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, "run") as run:
            p = Path(tmp)
            (p / "answer.json").write_text("[1,2]")
            for msg in ("[1,2]", "```json\n[1,2]\n```", "```\n[1,2]\n```", "SUBMIT"):
                self.assertEqual(runner.handle(p, msg, "white_star_emperor"), ([1, 2], None))
            run.assert_not_called()
            self.assertEqual(
                parse_reply("```python\n[1,2]\n```", file_case=True), ("code", "[1,2]")
            )

    def test_malformed(self):
        for msg, reason in [
            ("import json", "缺少"),
            ("```\nprint(1)", "不完整"),
            ("```\n   \n```", "为空"),
            ("```sh\ntrue\n```", "语言标签"),
            ("```json\n{}\n```", "整数数组"),
            ("```\nprint(1)\n```\n```\nprint(2)\n```", "多个"),
            ("说明\n```\nprint(1)\n```", "说明文字"),
        ]:
            with self.subTest(msg=msg), patch.object(runner, "run") as run:
                answer, output = runner.handle(Path("."), msg, "white_star_emperor")
                self.assertIsNone(answer)
                self.assertIn(reason, output)
                self.assertIn(EXAMPLE, output)
                self.assertIn("SUBMIT", output)
                run.assert_not_called()
        self.assertNotIn("SUBMIT", runner.handle(Path("."), "print(1)", "steel_plains")[1])

    def test_prompt(self):
        msg = with_example(ORIGINAL)
        self.assertIn(EXAMPLE, msg)
        self.assertIn("省略", msg)
        self.assertEqual(with_example(msg), msg)
