"""Verify runnable examples, visual assets, and generic public repository hygiene."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent


def test_custom_adapter_example_executes_cleanly() -> None:
    example = _REPO_ROOT / "examples" / "custom_adapter_quickstart.py"
    assert example.is_file()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-B", str(example)],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Cases passed:       40/40" in proc.stdout
    assert "Retroactive repaint:0.00%" in proc.stdout


def test_csv_audit_example_executes_cleanly() -> None:
    example = _REPO_ROOT / "examples" / "csv_audit_quickstart.py"
    assert example.is_file()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-B", str(example)],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "[REPAINT_DETECTED] tdx_zig_repaint_demo (tdx)" in proc.stdout
    assert "[REPAINT_DETECTED] tradingview_pine_lookahead_demo (tradingview)" in proc.stdout
    assert "[PASS] python_causal_clean_demo (python)" in proc.stdout


def test_docs_and_visual_assets_exist() -> None:
    for rel in [
        "README.md",
        "README.zh-CN.md",
        "PROVENANCE.md",
        "provenance/baseline.json",
        "docs/assets/banner.png",
        "docs/assets/demo-terminal.png",
        "docs/assets/causal-replay-flow.png",
    ]:
        p = _REPO_ROOT / rel
        assert p.is_file(), f"Missing required asset/doc: {rel}"
        assert p.stat().st_size > 0


def test_repository_public_hygiene_no_keys_or_local_paths() -> None:
    banned_regexes = [
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        re.compile(r"[A-Za-z]:\\\\"),
        re.compile(r"[A-Za-z]:\\Users\\"),
        re.compile(r"/Users/[A-Za-z0-9._-]+/"),
        re.compile(r"ChanProof-Clean-Core-V2"),
        re.compile(r"\braw_1m\b"),
        re.compile(r"\bRESOLUTION-03\b"),
        re.compile(r"\bCP(?:0[1-9]|[12][0-9]|3[0-6])\b"),
        re.compile(r"\bwowu14877\b"),
    ]
    this_file = Path(__file__).resolve()
    for path in _REPO_ROOT.rglob("*"):
        if not path.is_file() or any(
            part in {"__pycache__", ".pytest_cache", ".git", "artifacts"} for part in path.parts
        ):
            continue
        if path.resolve() == this_file:
            continue
        if path.suffix.lower() not in {".py", ".md", ".toml", ".json", ".txt", ".yml", ".yaml", ".csv"}:
            continue
        text = path.read_text(encoding="utf-8")
        for pattern in banned_regexes:
            assert not pattern.search(text), f"Forbidden pattern {pattern.pattern!r} found in {path}"
