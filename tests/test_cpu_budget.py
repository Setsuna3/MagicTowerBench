"""CPU is shared by all descendants of one sandbox, and reset each turn."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import tower_tool as runner


WORKER = """
import multiprocessing as mp, time
def burn(seconds):
    start = time.process_time()
    while time.process_time() - start < seconds:
        pass
def group(n, seconds):
    jobs = [mp.get_context("fork").Process(target=burn, args=(seconds,)) for _ in range(n)]
    for job in jobs:
        job.start()
    for job in jobs:
        job.join()
        assert job.exitcode == 0
"""


@unittest.skipUnless(Path("/usr/bin/bwrap").exists(), "requires bubblewrap")
class TrialBudget(unittest.TestCase):
    def run_code(self, code, wall=6):
        with tempfile.TemporaryDirectory() as root, patch.object(
            runner, "CPU_SECONDS", 1
        ), patch.object(runner, "WALL_SECONDS", wall):
            return runner.run(root, code)

    def test_parallel_grandchildren(self):
        out = self.run_code(WORKER + """
p = mp.get_context("fork").Process(target=group, args=(4, .5))
p.start()
p.join()
print('finished')
""")
        self.assertIn("CPU limit", out)
        self.assertNotIn("finished", out)

    def test_reaped_workers_and_new_budget(self):
        out = self.run_code(WORKER + """
for _ in range(4):
    group(1, .35)
print('finished')
""")
        self.assertIn("CPU limit", out)
        self.assertNotIn("finished", out)
        self.assertEqual(self.run_code(WORKER + "group(2, .15); print(42)"), "exit=0\n42\n")

    def test_wall_clock_independent(self):
        self.assertIn("timeout", self.run_code("import time; time.sleep(5)", wall=.15))
