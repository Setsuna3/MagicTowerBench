"""Cross-check the published snapshot."""
from pathlib import Path
import hashlib
import json
import re
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build
import evaluate
from verify_scores import score, ANCHORS, WHITE


class Release(unittest.TestCase):
    def test_offline_site(self):
        build.build(check_only=True)

    def test_readme_rankings(self):
        tables = []
        for name in ("README.md", "README.zh-CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            section = text.split("<!-- top-five -->")[1].split("<!-- /top-five -->")[0]
            rows = [line for line in section.splitlines() if line.startswith("|")][2:]
            self.assertEqual(len(rows), 5)
            tables.append(rows)
        self.assertEqual(*tables)
        self.assertEqual(tables[0][0], "| GPT-6.3 Astra | **93.74** | **11** | **20.00** | **48.26** | **25.48** |")

    def test_task_scores(self):
        data = json.loads((build.DATA / "scores.json").read_text(encoding="utf-8"))
        matrix = json.loads((build.DATA / "by-task.json").read_text(encoding="utf-8"))
        names = {t["key"]: t["name"] for t in data["tasks"]}
        self.assertEqual(data["version"], "v1.0")
        self.assertEqual(len(matrix), 11)
        for r in data["results"]:
            task = matrix[names[r["task"]]]
            self.assertEqual(task["max_points"], r["max_points"])
            self.assertEqual(task["scores"][data["models"][r["model"]]], r["points"])

    def test_localized_boards(self):
        original = json.loads((build.DATA / "scores.json").read_bytes())
        for page, alternate, matrix in [
            ("zh.html", "index.html", "by-task.json"),
            ("index.html", "zh.html", "by-task.en.json"),
        ]:
            source = (build.SITE / page).read_text(encoding="utf-8")
            self.assertIn(f'href="{alternate}"', source)
            self.assertNotIn("@@", source)
            payload = re.search(r'<script id="payload" type="application/json">(.*?)</script>', source, re.S)
            data = json.loads(payload[1])
            self.assertEqual(data["results"], original["results"])
            self.assertEqual([t["key"] for t in data["tasks"]], [t["key"] for t in original["tasks"]])
            self.assertEqual(len(set(t["name"] for t in data["tasks"])), 11)
            self.assertEqual(build.task_scores(data), json.loads((build.DATA / matrix).read_bytes()))
            if page == "index.html":
                self.assertNotRegex(source.replace(">中文</a>", "</a>"), r"[\u4e00-\u9fff]")

    def test_grass_order(self):
        replay = evaluate.simulator("steel_plains")
        self.assertEqual(replay([10, 14])["hp"] - replay([14, 10])["hp"], 57)

    def test_task_names(self):
        catalog = (ROOT / "docs/tasks.md").read_text(encoding="utf-8")
        self.assertEqual({p.name for p in (ROOT / "tasks").iterdir() if p.is_dir()}, set(evaluate.TASKS))
        for key, meta in evaluate.TASKS.items():
            self.assertIn(f"[{meta['name']}](../tasks/{key}/public/TASK.md) | `{key}`", catalog)

    @unittest.skipUnless((ROOT / "trajectories.zip").is_file(), "Requires the trajectories.zip release asset")
    def test_trajectories(self):
        data = json.loads((build.DATA / "scores.json").read_bytes())
        runs = {(r["model"], r["task"]): r for r in data["results"]}
        with ZipFile(ROOT / "trajectories.zip") as archive:
            for file in archive.namelist():
                if not file.endswith(".jsonl"):
                    continue
                header, *turns, result = map(json.loads, archive.read(file).splitlines())
                self.assertEqual(Path(file).parent.name, header["task"])
                self.assertEqual(header["task_name"], evaluate.TASKS[header["task"]]["name"])
                row = runs.pop((header["model"], header["task"]))
                self.assertEqual([t["turn"] for t in turns], list(range(1, row["turns"]+1)))
                candidates = [c for turn in turns for c in turn.get("candidates", [])]
                self.assertAlmostEqual(max((c["points"] for c in candidates), default=0), row["points"])
                for c in candidates:
                    points = score(dict(c, task=row["task"])) * row["max_points"] / 100
                    self.assertAlmostEqual(c["points"], points)
                for key in ("points", "status", "end", "best_s"):
                    self.assertEqual(result[key], row[key])
                answer = result["answer"]
                if answer is None:
                    self.assertIsNone(row["best_route_sha256"])
                    continue
                raw = (json.dumps(answer, indent=2) + "\n").encode()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row["best_route_sha256"])
                saved = turns[result["best_turn"]-1]["candidates"]
                self.assertIn(answer, [c["answer"] for c in saved])
        self.assertFalse(runs)

    def test_ranking(self):
        records = json.loads((build.DATA/"scores.json").read_text(encoding="utf-8"))["results"]
        expected_rows = [
            ("astra",93.7404,11,6), ("astra62",86.9078,11,5), ("neon",69.7142,10,5),
            ("sol",68.9116,10,5), ("astra6",68.3933,10,4), ("helium",65.5099,9,5),
            ("terra",50.7772,8,4), ("m4",49.8535,9,3), ("qwen4",48.5558,8,4),
            ("kimi32",43.8523,8,3), ("seed",38.5229,8,2), ("flash",32.7669,7,3),
            ("luna",25.8030,7,2),
        ]
        self.assertEqual({r["model"] for r in records}, {r[0] for r in expected_rows})
        for model, expected, wins, full in expected_rows:
            rows = [r for r in records if r["model"]==model]
            self.assertEqual(len(rows),11)
            self.assertEqual(sum(r["status"]=="win" for r in rows), wins)
            self.assertEqual(sum(r["points"]==r["max_points"] for r in rows), full)
            self.assertAlmostEqual(sum(r["points"] for r in rows),expected,places=4)

    def test_grass_exact_bonus(self):
        def points(hp):
            return score(dict(task="steel_plains", hp=hp, status="win"))
        self.assertAlmostEqual(points(1), 50 + 40 / 139)
        self.assertAlmostEqual(points(138), 90 - 40 / 139)
        self.assertEqual(points(139), 100)
        self.assertEqual(score(dict(task="steel_plains", status="no_score")), 0)

    def test_tree_exact_bonus(self):
        def points(hp):
            return score(dict(task="sapphire_tree", hp=hp, status="win"))
        self.assertEqual(points(626844), 0)
        self.assertEqual(points(1058411), 30)
        self.assertEqual(points(1312448), 60)
        self.assertAlmostEqual(points(1357037), 90 - 30 / 44590)
        self.assertEqual(points(1357038), 100)
        self.assertEqual(score(dict(task="sapphire_tree", status="no_score")), 0)

    def test_white_exact_bonus(self):
        def points(hp):
            return score(dict(task="white_star_emperor", hp=hp, status="win"))
        self.assertEqual(points(184062897), 60)
        self.assertAlmostEqual(points(185833589), 90 - 30 / 1770693)
        self.assertEqual(points(185833590), 100)
        self.assertEqual(score(dict(task="white_star_emperor", status="no_score")), 0)

    def test_reference_table(self):
        data = json.loads((build.DATA / "scores.json").read_bytes())
        guide = (ROOT / "docs/scoring.md").read_text(encoding="utf-8")
        for task in data["tasks"]:
            if task["group"] == 1:
                b, r = ANCHORS[task["key"]]
                cutoff = (b + 19*r + 19) // 20
                self.assertIn(f"| {task['name']} | {b:,} | {cutoff:,} | {r:,} |", guide)

    def test_references(self):
        for key,(b,r) in ANCHORS.items():
            for hp,value in [(b,30),(b+.95*(r-b),90),(r,100),(r+1,100)]:
                self.assertAlmostEqual(score(dict(task=key,hp=hp,status="win")),value)
        for hp,value in WHITE[1:]:
            self.assertEqual(score(dict(task="white_star_emperor",hp=hp,status="win")),value)

    def test_partial(self):
        for i in range(1,5):
            self.assertEqual(score(dict(task="magic_tower_50f",status="partial",milestone=i)),5*i)
        for milestone,expected in zip(("supply","arena","lava","cooled"),(5,10,20,25)):
            self.assertEqual(score(dict(task="fates_finale_ch1",status="partial",milestone=milestone)),expected)
        for v,expected in [(0,30),(56.04,100),(100,100)]:
            self.assertEqual(score(dict(task="fates_finale_ch1",hp=1,status="win",inventory_v2=v)),expected)
        self.assertEqual(score(dict(task="magic_tower_50f",status="no_score")),0)
        self.assertIsNone(score(dict(task="magic_tower_50f",status="excluded")))

    def test_docs_links(self):
        for file in ROOT.rglob("*.md"):
            for url in re.findall(r'\]\(([^)]+)\)',file.read_text(encoding="utf-8")):
                if url.startswith(("https://","http://","#")):
                    continue
                target=(file.parent/url.split("#")[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (file,url))
        for page in ("index.html", "zh.html"):
            for url in re.findall(r'(?:href|src)="([^"]+)"',(build.SITE/page).read_text(encoding="utf-8")):
                self.assertTrue((build.SITE/url).is_file(),url)
