"""Public package checks and offline runs with scripted model responses."""

from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import evaluate
from anytime import SaveReminders, History

if sys.platform.startswith("linux"):
    import run_agent


class TaskTest(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(len(evaluate.TASKS), 11)
        for case in evaluate.TASKS:
            with self.subTest(case=case):
                replay = evaluate.simulator(case)
                self.assertEqual(replay([])["points"], 0)
                self.assertIn("error", replay([True]))
                self.assertIn("error", replay(["1"]))
                self.assertIn("error", replay([10**20]))

    def test_uses_frozen_simulator(self):
        other = object()
        with patch.dict(sys.modules, {"wuzu": other}):
            replay = evaluate.simulator("cabin")
            self.assertEqual(replay([])["points"], 0)
            self.assertIs(sys.modules["wuzu"], other)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = "wilds"
            dest = root / "tasks" / case
            evaluate.export(case, dest)
            self.assertEqual({f.name for f in dest.iterdir()}, {"prompt.txt", "public"})
            with self.assertRaises(FileExistsError):
                evaluate.export(case, dest)
            with patch.object(evaluate, "ROOT", root):
                self.assertEqual(evaluate.verify(case), dest)
                (dest / "public" / "TASK.md").write_text("changed")
                with self.assertRaises(ValueError):
                    evaluate.verify(case)

    def test_reminders(self):
        notices = SaveReminders()
        self.assertEqual(notices.next(1, None, 301, False), "")
        self.assertTrue(notices.next(2, None, 300, False))
        self.assertEqual(notices.next(3, None, 299, False), "")
        self.assertTrue(notices.next(4, None, 90, False))
        self.assertEqual(notices.next(5, None, 60, False), "")
        self.assertEqual(SaveReminders().next(1, None, 20, True), "")

    def test_deadline_and_best(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = History(Path(tmp), lambda a: dict(won=True, score=1, hp=a[0]), (100,))
            for t, hp in [(40, 2), (60, 3), (80, 1), (101, 4)]:
                h.consider([hp], t, t, "file")
            self.assertEqual(h.summary()["grade"]["hp"], 3)
            self.assertEqual(json.loads((Path(tmp) / "answer.json").read_text()), [3])


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux runner")
class RunTest(unittest.TestCase):
    def test_feedback_and_timeout(self):
        @contextmanager
        def session(args):
            messages = []

            def ask(msg):
                messages.append(msg)
                if len(messages) == 1:
                    self.assertEqual(msg, (args.output / "prompt_sent.txt").read_text())
                    self.assertIn("```python\nprint(1 + 1)\n```", msg)
                    self.assertIn("省略", msg)
                    self.assertIn("stage3_model.txt", msg)
                    return "```\nprint('hello')\n```", {}
                self.assertIn("hello", msg)
                self.assertNotIn("points", msg)
                raise run_agent.Deadline()

            yield ask

        with tempfile.TemporaryDirectory() as folder:
            args = SimpleNamespace(
                output=Path(folder) / "run", case="steel_plains", model="fake", effort="high"
            )
            with patch.object(
                run_agent, "run", side_effect=["exit=0\nOK", "exit=0\nhello"]
            ):
                report = run_agent.evaluate(args, session)
            self.assertEqual(report["end"], "timeout")
            self.assertEqual(report["reply_format"], "python-fence-v2")
            self.assertEqual(report["points"], 0)
            self.assertFalse(report["ranked"])
