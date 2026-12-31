"""Message format for offline Python trials and final JSON routes."""

import json
import re

FORMAT = "python-fence-v2"
TAGGED_PYTHON = re.compile(r"```(?:python3?|py)\s*\n(.*?)\n```", re.S | re.I)
EXAMPLE = "```python\nprint(1 + 1)\n```"
ORIGINAL = "试算时，只回复一个以三个反引号和 python 开头的 Markdown Python 代码块。"
TRIAL = (
    "试算时，每轮只回复一个 Python 代码块。第一行写 ```python，"
    "从第二行开始写代码，最后一行单独写 ```。也可以省略第一行的 python 标签。\n"
    f"试算示例\n{EXAMPLE}\n"
)


def with_example(prompt):
    """Keep the fingerprinted task package intact, amend only the live instructions."""
    return prompt.replace(ORIGINAL, TRIAL, 1).replace(
        "单次最多 45 CPU 秒", "每轮所有进程合计最多 45 CPU 秒", 1
    )


def parse_reply(text, *, file_case):
    """Return (kind, payload). Only the caller's sandbox may execute code."""
    text = text.strip()
    # Preserve the original first-match behavior for explicitly tagged trials.
    tagged = TAGGED_PYTHON.search(text)
    if tagged and tagged[1].strip():
        return "code", tagged[1]

    text = text.replace("\r\n", "\n")
    submit = (
        "写好 answer.json 后单独回复 SUBMIT。"
        if file_case
        else "正式提交时直接回复 JSON 整数数组。"
    )

    def error(detail):
        return (
            "error",
            f"{detail}本轮未执行。请只回复一个 Python 代码块。\n{EXAMPLE}\n{submit}",
        )

    fences = list(re.finditer(r"(?m)^[ \t]*```([^`\n]*)$", text))
    if len(fences) > 2:
        return error("检测到多个代码围栏，请把试算合并到一个代码块。")
    if len(fences) == 1 or (fences and fences[-1][1].strip()):
        return error("代码围栏不完整，开头和结尾的三个反引号各占一行。")
    label = ""
    body = text
    if fences:
        opening, closing = fences
        label = opening[1].strip().lower()
        body = text[opening.end() + 1 : closing.start()].removesuffix("\n")
        if not body.strip():
            return error("代码块为空。")
        if label in {"python", "python3", "py"}:
            return "code", body
        if label and label != "json":
            return error("语言标签应为 python、python3、py 或留空。")
        if opening.start() or closing.end() != len(text):
            return error("请移除代码块外的说明文字。")

    # A bare fenced JSON route was already a submission before Python fallback.
    if body.lstrip().startswith("["):
        try:
            route = json.loads(body)
        except (ValueError, RecursionError):
            pass
        else:
            if isinstance(route, list):
                return "answer", route
    if label == "json":
        return error("JSON 提交应为整数数组。")
    if fences:
        return "code", body
    return error("缺少代码围栏，第一行写 ```python，最后一行单独写 ```。")
