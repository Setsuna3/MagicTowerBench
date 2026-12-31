"""Verify task packages, export blind inputs and grade JSON routes. No network."""

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import sys

from verify_scores import score, WEIGHT

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    t["key"]: t
    for t in json.loads((ROOT / "leaderboard/data/scores.json").read_text(encoding="utf-8"))[
        "tasks"
    ]
}
GAMES = {
    "steel_plains": ("grass", "Grass"),
    "spike_tower": ("jianjiao", "Jianjiao"),
    "white_star_emperor": ("white", "White"),
    "cabin": ("wuzu", "Wuzu"),
    "wilds": ("field_v2", "Field"),
    "illusion_tower_1": ("huan", "Tower"),
    "haunted_mansion": ("mansion", "Mansion"),
}


def verify(case):
    meta = TASKS[case]
    folder = ROOT / "tasks" / case
    files = [folder / "prompt.txt"]
    for f in (folder / "public").iterdir():
        if f.name == "__pycache__":
            continue
        if f.is_symlink() or not f.is_file() or f.name == "prompt.txt":
            raise ValueError(f"Unexpected task file: {f}")
        files.append(f)
    hashes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    if digest != meta["sha256"] or meta["max"] != WEIGHT[case]:
        raise ValueError(f"Incorrect package or weight: {case}")
    return folder


def export(case, dest):
    src = verify(case)
    dest.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(src / "prompt.txt", dest / "prompt.txt")
    shutil.copytree(
        src / "public", dest / "public", ignore=shutil.ignore_patterns("__pycache__")
    )


def simulator(case):
    """Load the verified original, never the contestant's writable copy."""
    folder = verify(case) / "public"
    # A host notebook may have imported another version of the same simulator.
    names = [p.stem for p in folder.glob("*.py")]
    saved = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    sys.path.insert(0, str(folder))
    try:
        if case in GAMES:
            name, cls = GAMES[case]
            game = getattr(importlib.import_module(name), cls)
            instance = game(folder / "stage3_model.txt") if case == "steel_plains" else game()

            def play(a):
                s = instance.replay(a)
                return dict(won=instance.won(s), hp=s.hp)

        elif case == "sapphire_tree":
            import tree_game

            tree = json.loads((folder / "map.json").read_text(encoding="utf-8"))

            def play(a):
                return tree_game.replay(tree, a)

        elif case == "mystic_stone_realm_2":
            import stone42

            def play(a):
                s = stone42.replay(a)
                return dict(
                    won=stone42.won(s),
                    hp=s.hp,
                    qi=s.qi,
                    completed=(s.done & stone42.REQUIRED).bit_count(),
                )

        elif case == "magic_tower_50f":
            import mt50_v2 as mt

            def play(a):
                s = mt.replay(a)
                bosses = {mt.B[u] for u in s.done} & {810, 820, 840, 849}
                return dict(won=s.top == 50, hp=s.hp, top=s.top, milestone=len(bosses))

        elif case == "fates_finale_ch1":
            import zhd_game

            def play(a):
                if len(a) > 10000:
                    raise ValueError("Too many actions")
                g = zhd_game.replay(a)
                mark = None
                if g.stage == 2:
                    mark = "cooled" if g.s.cooled else "lava"
                elif g.stage == 1:
                    mark = "arena"
                elif g.w.cleared(g.s, "21.8"):
                    mark = "supply"
                return dict(
                    won=g.won,
                    hp=g.s.hp,
                    milestone=mark,
                    inventory=g.inventory,
                    shortfall=g.shortfall,
                    inventory_v2=g.value if g.won else None,
                )

        else:
            raise ValueError(case)
    finally:
        sys.path.pop(0)
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(saved)

    def grade(actions):
        result = dict(task=case, won=False, status="no_score", milestone=None)
        try:
            if type(actions) is not list or any(type(x) is not int for x in actions):
                raise ValueError("Expected an integer array")
            result.update(play(actions))
        except (ValueError, IndexError, KeyError, AssertionError, OverflowError) as exc:
            result["error"] = str(exc) or "Invalid route"
        if result["won"]:
            result.update(status="win", milestone=None)
        elif result["milestone"]:
            result["status"] = "partial"
        result["score"] = score(result) / 100
        result["points"] = result["score"] * WEIGHT[case]
        result["max_points"] = WEIGHT[case]
        return result

    return grade


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    modes.add_parser("check")
    for name in ("export", "judge"):
        sub = modes.add_parser(name)
        sub.add_argument("case", choices=TASKS)
        sub.add_argument("destination" if name == "export" else "answer", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O")
    try:
        if args.command == "check":
            for case, meta in TASKS.items():
                test = simulator(case)([])
                if test["won"] or test["points"]:
                    raise ValueError(f"Unexpected initial result: {case}")
                print(case, meta["name"], meta["minutes"], "min")
        elif args.command == "export":
            export(args.case, args.destination)
        else:
            answer = json.loads(args.answer.read_bytes())
            result = simulator(args.case)(answer)
            print(json.dumps(result, ensure_ascii=False))
            return int("error" in result)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
