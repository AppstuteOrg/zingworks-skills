#!/usr/bin/env python3
"""
S1 — the sandbox that runs generated analysis code for the ib-skill pipeline.

Every script the agent writes during a path investigation goes through here
rather than being run directly, which buys three things:

1. **Network is blocked.** The socket layer is disabled inside the child
   process, so a generated script physically cannot post the user's data
   anywhere. This is what makes "the data stays on the machine" an enforced
   property rather than a promise.
2. **Artifacts are captured.** The directory is snapshotted before and after,
   so whatever the script produced (charts, tables) is reported back as a
   structured list instead of the agent having to guess.
3. **Failures are legible.** Exit code, stderr tail and duration come back in
   a fixed shape, which is what the retry loop in phase 5.3 reads.

Usage:
    python run_task.py --script task_01.py --workdir .ib/run-1/paths/p1/artifacts
    python run_task.py --script t.py --workdir out --timeout 60 --json-out result.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

TOOL_VERSION = "0.1.0"
DEFAULT_TIMEOUT = 120
OUTPUT_LIMIT = 8000

CHART_SUFFIXES = {".png", ".jpg", ".jpeg", ".svg", ".pdf"}
TABLE_SUFFIXES = {".csv", ".tsv", ".parquet", ".xlsx"}
DATA_SUFFIXES = {".json"}
TEXT_SUFFIXES = {".md", ".txt"}

# Runs inside the child process before the target script. `socket` is disabled
# at the call level rather than by blocking the import: pandas imports
# urllib.parse for pure string parsing, so an import-level block would break
# ordinary local file reads while adding no real safety.
GUARD_PREAMBLE = '''
import socket as _socket

def _network_blocked(*_args, **_kwargs):
    raise RuntimeError(
        "ib-skill sandbox: network access is disabled. "
        "Analysis must run entirely against the local files."
    )

_socket.socket = _network_blocked
_socket.create_connection = _network_blocked
if hasattr(_socket, "create_server"):
    _socket.create_server = _network_blocked
'''

RUNNER_TEMPLATE = GUARD_PREAMBLE + '''
import os, runpy, sys

_target = os.environ["IB_SKILL_TARGET"]
sys.argv = [_target]
runpy.run_path(_target, run_name="__main__")
'''


def _classify(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in CHART_SUFFIXES:
        return "chart"
    if suffix in TABLE_SUFFIXES:
        return "table"
    if suffix in DATA_SUFFIXES:
        return "data"
    if suffix in TEXT_SUFFIXES:
        return "text"
    return "other"


def _snapshot(directory: Path) -> dict[str, float]:
    """Map every file under `directory` to its mtime, for before/after diffing."""
    snapshot: dict[str, float] = {}
    if not directory.exists():
        return snapshot
    for path in directory.rglob("*"):
        if path.is_file():
            try:
                snapshot[str(path.relative_to(directory))] = path.stat().st_mtime
            except OSError:
                continue
    return snapshot


def _truncate(text: str, limit: int = OUTPUT_LIMIT) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    half = limit // 2
    return text[:half] + "\n…[truncated]…\n" + text[-half:], True


def run_script(
    script: Path,
    workdir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    python: str | None = None,
) -> dict[str, Any]:
    """Run `script` with its working directory set to `workdir`, sandboxed."""
    workdir.mkdir(parents=True, exist_ok=True)
    before = _snapshot(workdir)

    env = dict(os.environ)
    env["IB_SKILL_TARGET"] = str(script.resolve())
    env["MPLBACKEND"] = "Agg"          # charts render headless, never try to open a window
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    with tempfile.NamedTemporaryFile("w", suffix="_ib_runner.py", delete=False, encoding="utf-8") as fh:
        fh.write(RUNNER_TEMPLATE)
        runner_path = Path(fh.name)

    started = time.monotonic()
    timed_out = False
    try:
        completed = subprocess.run(
            [python or sys.executable, str(runner_path)],
            cwd=str(workdir),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        stdout, stderr, returncode = completed.stdout, completed.stderr, completed.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        returncode = -1
    finally:
        runner_path.unlink(missing_ok=True)

    duration = round(time.monotonic() - started, 2)
    after = _snapshot(workdir)

    artifacts = []
    for rel, mtime in sorted(after.items()):
        if rel in before and before[rel] == mtime:
            continue
        full = workdir / rel
        artifacts.append({
            "path": rel,
            "kind": _classify(full),
            "size_bytes": full.stat().st_size if full.exists() else 0,
            "changed": "modified" if rel in before else "created",
        })

    out_text, out_trunc = _truncate(stdout or "")
    err_text, err_trunc = _truncate(stderr or "")

    if timed_out:
        status = "timeout"
    elif returncode == 0:
        status = "ok"
    else:
        status = "error"

    result: dict[str, Any] = {
        "tool_version": TOOL_VERSION,
        "status": status,
        "returncode": returncode,
        "duration_seconds": duration,
        "timeout_seconds": timeout,
        "script": str(script),
        "workdir": str(workdir),
        "stdout": out_text,
        "stderr": err_text,
        "output_truncated": out_trunc or err_trunc,
        "artifacts": artifacts,
        "chart_count": sum(1 for a in artifacts if a["kind"] == "chart"),
        "table_count": sum(1 for a in artifacts if a["kind"] == "table"),
    }
    if status == "error":
        # The retry loop reads this; the last lines of a traceback are the part
        # that actually says what to fix.
        result["error_tail"] = "\n".join(err_text.strip().splitlines()[-12:])
    if status == "timeout":
        result["error_tail"] = f"Script exceeded the {timeout}s limit and was stopped."
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a generated analysis script in the ib-skill sandbox.")
    parser.add_argument("--script", required=True, help="the Python file to execute")
    parser.add_argument("--workdir", required=True, help="working directory; artifacts are captured here")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--json-out", default=None, help="write the result JSON here as well as stdout")
    args = parser.parse_args(argv)

    script = Path(args.script)
    if not script.is_file():
        print(json.dumps({"status": "error", "error_tail": f"Script not found: {script}"}), file=sys.stdout)
        return 1

    result = run_script(script, Path(args.workdir), timeout=args.timeout)
    payload = json.dumps(result, indent=2)

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
    print(payload)

    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
