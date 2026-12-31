"""Unranked, timed runs against a Chat Completions endpoint on Linux."""

import argparse
import http.client
import json
from pathlib import Path
import signal
import stat
import sys
import tempfile
import time

from anytime import History, SaveReminders, save
from evaluate import TASKS, export, simulator
from standard_client import standard, RunError
from tower_tool import run
from reply_format import FORMAT, parse_reply, with_example


class Deadline(BaseException):
    pass


def expire(*_):
    raise Deadline()


def read_answer(task):
    path = task / "answer.json"
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            return None
        answer = json.loads(path.read_bytes())
        if type(answer) is list and all(type(x) is int for x in answer):
            return answer
    except (OSError, ValueError, RecursionError):
        pass
    return None


def handle(task, reply, case):
    text = reply.strip()
    if case != "steel_plains" and text == "SUBMIT":
        data = read_answer(task)
        if data is None:
            return (
                None,
                "未读到有效的 answer.json。请用 Python 保存 JSON 整数数组，再回复 SUBMIT。",
            )
        return data, None
    kind, value = parse_reply(text, file_case=case != "steel_plains")
    if kind == "code":
        return None, run(task, value)
    if kind == "answer":
        return value, None
    return None, value


def evaluate(args, session=standard):
    case = args.case
    args.seconds = TASKS[case]["minutes"] * 60
    out = args.output.resolve()
    grade = simulator(case)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / case
        export(case, folder)
        task = folder / "public"
        if run(task, "print('OK')").strip() != "exit=0\nOK":
            raise RunError("Sandbox unavailable")
        msg = with_example((folder / "prompt.txt").read_text(encoding="utf-8"))
        out.mkdir(exist_ok=False, parents=True)
        (out / "prompt_sent.txt").write_text(msg, encoding="utf-8")
        history = History(out, grade, tuple(range(300, args.seconds + 1, 300)))
        notices = SaveReminders()
        report = dict(
            ranked=False,
            reply_format=FORMAT,
            case=case,
            task_sha256=TASKS[case]["sha256"],
            model=args.model,
            effort=args.effort,
            budget_s=args.seconds,
            turns=0,
            usage=[],
            end="submitted",
        )
        old = signal.signal(signal.SIGALRM, expire)
        start = time.monotonic()

        def elapsed():
            return time.monotonic() - start

        try:
            signal.setitimer(signal.ITIMER_REAL, args.seconds)
            with session(args) as ask:
                while True:
                    reply, usage = ask(msg)
                    report["turns"] += 1
                    turn = report["turns"]
                    report["usage"].append(usage)
                    answer, feedback = handle(task, reply, case)
                    if answer is not None:
                        history.consider(answer, elapsed(), turn, "submit")
                        break
                    history.consider(read_answer(task), elapsed(), turn, "file")
                    left = max(0, args.seconds - elapsed())
                    won = history.best is not None and history.best["grade"]["won"]
                    notice = notices.next(turn, None, left, won)
                    msg = f"评测器返回（第 {turn} 轮，剩余约 {int(left)} 秒）\n"
                    if notice:
                        msg += notice + "\n"
                    msg += feedback
                    print(
                        f"turn {turn} | {int(left)} s remaining | solved {won}",
                        flush=True,
                    )
        except Deadline:
            report["end"] = "timeout"
            history.consider(read_answer(task), args.seconds, report["turns"], "file")
        except (OSError, ValueError, http.client.HTTPException, RunError) as exc:
            report["end"] = "client_error"
            report["error"] = (
                str(exc) if isinstance(exc, RunError) else type(exc).__name__
            )
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)
            report.update(
                elapsed_s=elapsed(), reminders=notices.sent, **history.summary()
            )
            report["first_win_s"] = next(
                (x["seconds"] for x in history.improvements if x["grade"]["won"]), None
            )
            report["points"] = report["grade"].get("points", 0)
            save(out / "run.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=TASKS)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--base-url", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--key-env")
    p.add_argument("--allow-remote", action="store_true")
    p.add_argument("--effort", choices=["high", "omit"], default="high")
    args = p.parse_args()
    args.temperature = args.max_tokens = None
    if args.effort == "omit":
        args.effort = None
    if not __debug__ or not sys.platform.startswith("linux"):
        p.error("Use Linux with Python assertions enabled")
    try:
        r = evaluate(args)
    except (RunError, OSError, ValueError) as exc:
        p.error(str(exc))
    print(r["end"], r.get("error", ""), r["points"], "points")
    return int(r["end"] == "client_error")


if __name__ == "__main__":
    sys.exit(main())
