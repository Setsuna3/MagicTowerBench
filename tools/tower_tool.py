"""Local execution of contestant code in a Linux bubblewrap sandbox."""

import os
from pathlib import Path
import subprocess
import tempfile
import time


CPU_SECONDS = 45
WALL_SECONDS = 50


def _cpu_ticks(pid):
    """Linux process CPU plus waited children and still-live descendants."""
    total = 0
    pending = [str(pid)]
    seen = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        proc = Path("/proc", current)
        try:
            # Read parent first so a child reaped during this scan isn't
            # charged both directly and via its parent's cutime/cstime.
            fields = (proc / "stat").read_bytes().rsplit(b")", 1)[1].split()
            total += sum(map(int, fields[11:15]))
            # stat includes all threads. Each thread has its own children.
            for task in (proc / "task").iterdir():
                try:
                    pending.extend((task / "children").read_text().split())
                except (FileNotFoundError, ProcessLookupError):
                    pass
        except (FileNotFoundError, ProcessLookupError):
            pass
    return total


def _wait(proc):
    deadline = time.monotonic() + WALL_SECONDS
    ticks = CPU_SECONDS * os.sysconf("SC_CLK_TCK")
    try:
        while True:
            # Keep the exited bwrap process available for a final CPU sample.
            exited = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            if _cpu_ticks(proc.pid) >= ticks:
                return f"CPU limit ({CPU_SECONDS} s total across all processes)"
            if exited is not None:
                return proc.wait()
            left = deadline - time.monotonic()
            if left <= 0:
                return f"timeout ({WALL_SECONDS} s)"
            time.sleep(min(0.01, left))
    finally:
        # --die-with-parent also tears down the sandbox on a session deadline.
        if proc.poll() is None:
            proc.kill()
        proc.wait()


def run(root, code):
    args = [
        "/usr/bin/bwrap",
        "--new-session",
        "--die-with-parent",
        "--unshare-all",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--setenv",
        "PYTHONDONTWRITEBYTECODE",
        "1",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--bind",
        str(root),
        "/task",
        "--chdir",
        "/task",
        "--",
        "/usr/bin/prlimit",
        "--as=1610612736",
        f"--cpu={CPU_SECONDS}",
        "--fsize=16777216",
        "--nofile=128",
        "--",
        "/usr/bin/python3",
        "-c",
        code,
    ]
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT
        )
        status = _wait(proc)
        out.seek(0)
        return f"exit={status}\n" + out.read(16000).decode("utf-8", "replace")
