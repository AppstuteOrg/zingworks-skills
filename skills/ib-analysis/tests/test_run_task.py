"""Tests for S1, the sandbox.

The important ones here are the guarantees the rest of the pipeline leans on:
network really is blocked, artifacts really are captured, and failures come
back in a shape the retry loop can act on.
"""
import json
from pathlib import Path

import pytest

import run_task
from run_task import run_script


@pytest.fixture
def workdir(tmp_path: Path) -> Path:
    d = tmp_path / "artifacts"
    d.mkdir()
    return d


def write_script(tmp_path: Path, body: str, name: str = "task.py") -> Path:
    path = tmp_path / name
    path.write_text(body.strip() + "\n", encoding="utf-8")
    return path


# ------------------------------------------------------------- happy path

def test_successful_script_reports_ok(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, "print('hello from the task')")
    result = run_script(script, workdir, timeout=60)

    assert result["status"] == "ok"
    assert result["returncode"] == 0
    assert "hello from the task" in result["stdout"]
    assert result["duration_seconds"] >= 0


def test_script_runs_with_cwd_set_to_workdir(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, "import os; print(os.getcwd())")
    result = run_script(script, workdir, timeout=60)
    assert str(workdir.resolve()) in result["stdout"]


# ------------------------------------------------------- artifact capture

def test_created_files_are_captured_and_classified(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, """
import pathlib
pathlib.Path("summary.csv").write_text("a,b\\n1,2\\n")
pathlib.Path("chart.png").write_bytes(b"\\x89PNG fake")
pathlib.Path("notes.md").write_text("hi")
""")
    result = run_script(script, workdir, timeout=60)

    by_path = {a["path"]: a for a in result["artifacts"]}
    assert by_path["summary.csv"]["kind"] == "table"
    assert by_path["chart.png"]["kind"] == "chart"
    assert by_path["notes.md"]["kind"] == "text"
    assert all(a["changed"] == "created" for a in result["artifacts"])
    assert result["chart_count"] == 1
    assert result["table_count"] == 1


def test_pre_existing_untouched_files_are_not_reported(tmp_path: Path, workdir: Path):
    (workdir / "old.csv").write_text("x\n", encoding="utf-8")
    script = write_script(tmp_path, "import pathlib; pathlib.Path('new.csv').write_text('y')")

    result = run_script(script, workdir, timeout=60)

    paths = {a["path"] for a in result["artifacts"]}
    assert paths == {"new.csv"}


def test_nested_artifacts_are_found(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, """
import pathlib
pathlib.Path("charts").mkdir()
pathlib.Path("charts/trend.png").write_bytes(b"x")
""")
    result = run_script(script, workdir, timeout=60)
    assert any(a["path"].endswith("trend.png") and a["kind"] == "chart" for a in result["artifacts"])


# ----------------------------------------------------------- network block

def test_socket_creation_is_blocked(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, """
import socket
socket.socket()
""")
    result = run_script(script, workdir, timeout=60)

    assert result["status"] == "error"
    assert "network access is disabled" in result["stderr"]


def test_outbound_connection_is_blocked(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, """
import socket
socket.create_connection(("example.com", 80), timeout=5)
""")
    result = run_script(script, workdir, timeout=60)

    assert result["status"] == "error"
    assert "network access is disabled" in result["stderr"]


def test_urllib_parse_still_works(tmp_path: Path, workdir: Path):
    """pandas imports urllib.parse for plain string handling — blocking the
    import outright would break ordinary local file reads."""
    script = write_script(tmp_path, """
from urllib.parse import urlparse
print(urlparse("https://example.com/a").netloc)
""")
    result = run_script(script, workdir, timeout=60)

    assert result["status"] == "ok"
    assert "example.com" in result["stdout"]


def test_pandas_can_still_read_local_files(tmp_path: Path, workdir: Path):
    (workdir / "in.csv").write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    script = write_script(tmp_path, """
import pandas as pd
df = pd.read_csv("in.csv")
print("rows", len(df))
df.describe().to_csv("described.csv")
""")
    result = run_script(script, workdir, timeout=120)

    assert result["status"] == "ok", result.get("error_tail")
    assert "rows 2" in result["stdout"]
    assert any(a["path"] == "described.csv" for a in result["artifacts"])


def test_matplotlib_renders_headless(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, """
import matplotlib.pyplot as plt
plt.plot([1, 2, 3], [2, 4, 8])
plt.savefig("line.png")
""")
    result = run_script(script, workdir, timeout=180)

    assert result["status"] == "ok", result.get("error_tail")
    assert result["chart_count"] == 1


# ------------------------------------------------------------- failures

def test_failing_script_returns_actionable_error_tail(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, "raise ValueError('column Revenue not found')")
    result = run_script(script, workdir, timeout=60)

    assert result["status"] == "error"
    assert result["returncode"] != 0
    assert "column Revenue not found" in result["error_tail"]


def test_timeout_is_reported_as_timeout_not_error(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, "import time; time.sleep(30)")
    result = run_script(script, workdir, timeout=2)

    assert result["status"] == "timeout"
    assert "exceeded" in result["error_tail"]


def test_partial_artifacts_survive_a_failure(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, """
import pathlib
pathlib.Path("partial.csv").write_text("done before the crash")
raise RuntimeError("boom")
""")
    result = run_script(script, workdir, timeout=60)

    assert result["status"] == "error"
    assert any(a["path"] == "partial.csv" for a in result["artifacts"])


def test_long_output_is_truncated(tmp_path: Path, workdir: Path):
    script = write_script(tmp_path, "print('x' * 50000)")
    result = run_script(script, workdir, timeout=60)

    assert result["output_truncated"] is True
    assert len(result["stdout"]) < 20000
    assert "truncated" in result["stdout"]


# ------------------------------------------------------------------- CLI

def test_cli_writes_result_json(tmp_path: Path, workdir: Path, capsys):
    script = write_script(tmp_path, "print('ok')")
    out = tmp_path / "result.json"

    rc = run_task.main(["--script", str(script), "--workdir", str(workdir), "--json-out", str(out)])

    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8"))["status"] == "ok"
    json.loads(capsys.readouterr().out)


def test_cli_reports_missing_script(tmp_path: Path, workdir: Path, capsys):
    rc = run_task.main(["--script", str(tmp_path / "nope.py"), "--workdir", str(workdir)])
    assert rc == 1
    assert "not found" in capsys.readouterr().out


def test_cli_exit_code_signals_failure(tmp_path: Path, workdir: Path, capsys):
    script = write_script(tmp_path, "raise SystemExit(3)")
    rc = run_task.main(["--script", str(script), "--workdir", str(workdir)])
    capsys.readouterr()
    assert rc == 1
