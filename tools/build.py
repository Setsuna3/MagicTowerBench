"""Build the offline leaderboard and verify the published data, using only Python."""
import html
import json
from pathlib import Path
import re
import sys

from verify_scores import WEIGHT, check

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "leaderboard"
DATA = SITE / "data"


def validated_data():
    check(DATA)
    scores = json.loads((DATA / "scores.json").read_text(encoding="utf-8"))
    tasks = {t["key"]: t for t in scores["tasks"]}
    assert scores["models"] and scores["common"] == list(range(len(WEIGHT)))
    assert all(t["max"] == WEIGHT[k] for k,t in tasks.items())
    for m in scores["models"]:
        assert [r["task"] for r in scores["results"] if r["model"] == m] == list(tasks)
    for row in scores["results"]:
        t = row["task"]
        assert row["budget_s"] == 60*tasks[t]["minutes"]
        best = row["best_s"]
        assert (best is None) == (row["status"] == "no_score")
        if best is not None:
            assert 0 < best <= row["budget_s"]
            if row["status"] == "win":
                assert 0 < row["first_win_s"] <= best
    return scores


def task_scores(data):
    records = {(r["task"], r["model"]): r["points"] for r in data["results"]}
    return {
        task["name"]: {
            "max_points": task["max"],
            "scores": {name: records[task["key"], model]
                       for model, name in data["models"].items()},
        }
        for task in data["tasks"]
    }


def render(template, scores, locales, lang, other):
    text = locales[lang]
    data = scores
    if "tasks" in text:
        assert set(text["tasks"]) == {t["key"] for t in scores["tasks"]}
        assert len(text["groups"]) == len(scores["groups"])
        tasks = [dict(t, name=text["tasks"][t["key"]]) for t in scores["tasks"]]
        data = dict(scores, tasks=tasks, groups=text["groups"])
    tokens = dict(text, lang=lang, other=other, alternate=locales[other]["page"])
    tokens = {k: html.escape(v) for k, v in tokens.items() if isinstance(v, str)}
    tokens["DATA"] = json.dumps(data, ensure_ascii=False, indent=2).replace("<", r"\u003c")
    tokens["UI"] = json.dumps(text["labels"], ensure_ascii=False).replace("<", r"\u003c")
    page = re.sub(r"@@(\w+)@@", lambda m: tokens[m[1]], template)
    matrix = json.dumps(task_scores(data), ensure_ascii=False, indent=2)
    suffix = "" if lang == "zh-CN" else "." + lang
    return {
        text["page"]: page.encode("utf-8"),
        f"data/by-task{suffix}.json": (matrix + "\n").encode("utf-8"),
    }


def top_five(data, lang, labels):
    groups = labels.get("groups", data["groups"])
    rows = []
    for model, name in data["models"].items():
        results = [r for r in data["results"] if r["model"] == model]
        scores = [sum(r["points"] for r, t in zip(results, data["tasks"]) if t["group"] == g)
                  for g in range(len(groups))]
        rows.append((name, sum(r["points"] for r in results),
                     sum(r["status"] == "win" for r in results), *scores))
    rows.sort(key=lambda row: row[1], reverse=True)
    leaders = [max(column) for column in list(zip(*rows))[1:]]
    if lang == "en":
        intro = f"Top 5 of {len(rows)} models by overall score."
        header = ["Model", "Overall", "Clears", *groups]
    else:
        intro = f"共 {len(rows)} 款模型参评，按总分列出前五名。"
        header = ["模型", "总分", "通关题数", *groups]
    lines = [intro, "", "| " + " | ".join(header) + " |", "|---|" + "---:|" * len(leaders)]
    for name, *values in rows[:5]:
        cells = [name]
        for i, (value, best) in enumerate(zip(values, leaders)):
            cell = str(value) if i == 1 else f"{value:.2f}"
            cells.append(f"**{cell}**" if abs(value - best) < 1e-9 else cell)
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build(check_only=False):
    data = validated_data()
    template = (ROOT/"tools/page.html.in").read_text(encoding="utf-8")
    locales = json.loads((ROOT/"tools/locales.json").read_text(encoding="utf-8"))
    outputs = render(template, data, locales, "zh-CN", "en")
    outputs.update(render(template, data, locales, "en", "zh-CN"))
    files = {SITE / name: value for name, value in outputs.items()}
    for lang, name in (("en", "README.md"), ("zh-CN", "README.zh-CN.md")):
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        start, end = "<!-- top-five -->", "<!-- /top-five -->"
        assert text.count(start) == text.count(end) == 1
        prefix, rest = text.split(start)
        _, suffix = rest.split(end)
        table = top_five(data, lang, locales[lang])
        files[path] = f"{prefix}{start}\n\n{table}\n\n{end}{suffix}".encode("utf-8")
    for path, value in files.items():
        if check_only:
            if path.read_bytes() != value:
                raise ValueError(f"Published file out of sync: {path.relative_to(ROOT)}")
        else:
            path.write_bytes(value)


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([],["--check"]):
        raise SystemExit("Use python3 tools/build.py [--check] without -O")
    build(bool(sys.argv[1:]))
