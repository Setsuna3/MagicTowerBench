"""Trusted side of the benchmark. Scores and references are excluded from model feedback."""

import json

DEADLINES = tuple(range(300, 1801, 300))


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


class History:
    def __init__(self, root, grader, deadlines=DEADLINES):
        self.root = root
        self.grader = grader
        self.deadlines = deadlines
        self.best = None
        self.improvements = []
        self.last = None

    def consider(self, answer, elapsed, turn, source):
        if answer is None or elapsed > self.deadlines[-1]:
            return
        if source == "file" and answer == self.last:
            return
        grade = self.grader(answer)
        record = dict(
            seconds=elapsed, turn=turn, source=source, grade=grade, answer=answer
        )
        with (self.root / "candidates.jsonl").open("a") as f:
            print(json.dumps(record, ensure_ascii=False), file=f)
        self.last = answer
        if not grade["won"] and grade["score"] <= 0:
            return

        def rank(item):
            g = item["grade"]
            return (
                g["won"],
                g["score"],
                g.get("inventory_v2", g.get("hp", 0)) if g["won"] else g.get("hp", 0),
            )

        if self.best is None or rank(record) > rank(self.best):
            self.improvements.append(record)
            self.best = record
            save(self.root / "answer.json", answer)
            save(self.root / "best.json", record)

    def summary(self):
        empty = dict(won=False, score=0)
        snapshots = {}
        for limit in self.deadlines:
            item = next(
                (r for r in reversed(self.improvements) if r["seconds"] <= limit), None
            )
            snapshots[str(limit)] = (
                {k: v for k, v in item.items() if k != "answer"}
                if item
                else dict(grade=empty)
            )
        return dict(
            grade=self.best["grade"] if self.best else empty,
            best_turn=self.best["turn"] if self.best else None,
            snapshots=snapshots,
        )


class SaveReminders:
    """At most one warning per level, only on the next ordinary model turn."""

    def __init__(self):
        self.sent = []

    def next(self, turn, turns_left, seconds_left, won):
        if won or (turns_left is not None and turns_left <= 0) or seconds_left <= 0:
            return ""
        if seconds_left <= 90 or (turns_left is not None and turns_left <= 2):
            level = "urgent"
        elif seconds_left <= 300 or (turns_left is not None and turns_left <= 5):
            level = "save"
        else:
            return ""
        if self.sent and (level == "save" or self.sent[-1]["level"] == "urgent"):
            return ""
        self.sent.append(
            dict(
                before_turn=turn + 1,
                level=level,
                turns_left=turns_left,
                seconds_left=round(seconds_left, 2),
            )
        )
        advice = (
            "请立即用下一次试算回放并保存当前最好的合法答案。无需预留一轮正式提交。"
            if level == "urgent"
            else "请先用题目模拟器回放并保存一条满足目标的路线，再用剩余预算优化。"
        )
        return (
            "评测器尚未留存满足完整目标的答案。"
            + advice
            + "请将 JSON 整数数组写入 answer.json，评测器自动保留历史最佳。"
        )
