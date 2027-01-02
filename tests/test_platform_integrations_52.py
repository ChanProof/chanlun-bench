"""Verification suite for the 5-platform dual-snapshot integration adapters & tutorials."""

from __future__ import annotations

import ast
import base64
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_INTEGRATIONS_DIR = _REPO_ROOT / "examples" / "integrations"
_TUTORIALS_DIR = _REPO_ROOT / "docs" / "tutorials"

_EXPECTED_SCRIPTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "01_tongdaxin_gbk_snapshot_exporter.py",
        (
            "[REPAINT_DETECTED] tdx_zig_k40_vs_k80",
            "[PASS] tdx_causal_l1_k40_vs_k80",
            "repaint=0.00%",
        ),
    ),
    (
        "02_tradingview_pine_exporter_and_audit.py",
        (
            "[REPAINT_DETECTED] tv_pine_lookahead_on_k40_vs_k80",
            "[PASS] tv_pine_causal_confirmed_k40_vs_k80",
            "repaint=0.00%",
        ),
    ),
    (
        "03_backtrader_indicator_causal_wrapper.py",
        (
            "[REPLAY] bt_retroactive_swing_rewriter: passed=False",
            "[REPLAY] bt_causal_right_bar_fractal:   passed=True",
            "[PASS] bt_causal_k40_vs_k80",
        ),
    ),
    (
        "04_freqtrade_populate_indicators_auditor.py",
        (
            "[REPAINT_DETECTED] freqtrade_leaky_shift_and_global_max",
            "[PASS] freqtrade_causal_trailing_window",
            "repaint=0.00%",
        ),
    ),
    (
        "05_pandas_vector_research_leak_auditor.py",
        (
            "[REPAINT_DETECTED] vector_center_true_fwd_corr_premature",
            "causal_order_violations=1",
            "[PASS] vector_causal_trailing_right_bar_lock",
        ),
    ),
)

_BANNED_INTERNAL_JARGON_B64: tuple[str, ...] = (
    "57un5ZCI5oiQ5pWZ5a2m56S65L6b",  # internal jargon 1
    "5b6F5Lq65bel5aSN5qC4",          # internal jargon 2
    "5pys5Zyw57Si5byV",              # internal jargon 3
    "5ZCI5oiQ566X5L6b",              # internal jargon 4
    "6ZSB5a6a566x5L2T5YGP56e7IDAuMDA=",  # internal jargon 5
)


def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


@pytest.mark.parametrize("script_name,expected_markers", _EXPECTED_SCRIPTS)
def test_integration_script_executes_identically_normal_and_optimized(
    script_name: str,
    expected_markers: tuple[str, ...],
) -> None:
    script_path = _INTEGRATIONS_DIR / script_name
    _check(script_path.is_file(), f"Missing integration script: {script_path}")

    # 1. AST bare `assert` count must be strictly 0
    tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=script_name)
    bare_asserts = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
    _check(not bare_asserts, f"{script_name} contains bare assert statement(s) at lines {bare_asserts}")

    # 2. Execute in both normal (`-B`) and optimized (`-O -B`) modes
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    env["PYTHONUTF8"] = "1"

    proc_normal = subprocess.run(
        [sys.executable, "-B", str(script_path)],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    _check(
        proc_normal.returncode == 0,
        f"{script_name} failed in normal mode ({proc_normal.returncode}): {proc_normal.stderr}",
    )

    proc_opt = subprocess.run(
        [sys.executable, "-O", "-B", str(script_path)],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    _check(
        proc_opt.returncode == 0,
        f"{script_name} failed in -O mode ({proc_opt.returncode}): {proc_opt.stderr}",
    )
    _check(
        proc_normal.stdout == proc_opt.stdout,
        f"{script_name} stdout differed between normal and -O mode",
    )

    for marker in expected_markers:
        _check(
            marker in proc_normal.stdout,
            f"Expected marker {marker!r} missing from {script_name} stdout:\n{proc_normal.stdout}",
        )


def test_pine_exporter_and_bilingual_tutorials_integrity() -> None:
    pine_path = _TUTORIALS_DIR / "tradingview_non_repainting_exporter.pine"
    en_guide = _TUTORIALS_DIR / "01_Five_Platform_Anti_Repaint_Guide_EN.md"
    zh_guide = _TUTORIALS_DIR / "02_五平台导出CSV与防未来函数实战指南_ZH.md"

    for p in (pine_path, en_guide, zh_guide):
        _check(p.is_file(), f"Missing tutorial deliverable: {p}")
        _check(p.stat().st_size > 200, f"Deliverable unexpectedly small: {p}")

    pine_text = pine_path.read_text(encoding="utf-8")
    _check("//@version=5" in pine_text, "Pine exporter must target Pine Script v5")
    _check("barmerge.lookahead_off" in pine_text, "Pine exporter must enforce lookahead_off")
    _check("barstate.isconfirmed" in pine_text, "Pine exporter must gate state updates on barstate.isconfirmed")

    for guide in (en_guide, zh_guide):
        g_text = guide.read_text(encoding="utf-8")
        _check("https://chanproof.com/benchmarks/csv-check" in g_text, f"Missing csv-check link in {guide.name}")
        _check("chanlun-bench" in g_text and "ChanProof" in g_text, f"Missing brand anchors in {guide.name}")

    # Verify bidirectional README links and relative Markdown links
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for md_path in (_REPO_ROOT / "README.md", _REPO_ROOT / "README.zh-CN.md", en_guide, zh_guide):
        md_text = md_path.read_text(encoding="utf-8")
        if md_path.name.startswith("README"):
            _check("01_Five_Platform_Anti_Repaint_Guide_EN.md" in md_text, f"Missing EN guide link in {md_path.name}")
            _check("02_五平台导出CSV与防未来函数实战指南_ZH.md" in md_text, f"Missing ZH guide link in {md_path.name}")
        for m in link_re.finditer(md_text):
            raw_link = m.group(1).strip()
            if raw_link.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel_part = raw_link.split("#", 1)[0]
            if not rel_part:
                continue
            resolved = (md_path.parent / rel_part).resolve()
            _check(resolved.exists(), f"Broken relative link in {md_path.name}: {raw_link}")


def test_integrations_and_tutorials_zero_internal_jargon_and_l1_l6_scope() -> None:
    banned_phrases = [base64.b64decode(tok).decode("utf-8") for tok in _BANNED_INTERNAL_JARGON_B64]
    overreach_re = re.compile(r"\b(?:b[123]_price|stop_anchor|L[789])\b")

    targets = [
        *sorted(_INTEGRATIONS_DIR.glob("*.py")),
        *sorted(_TUTORIALS_DIR.glob("*")),
    ]
    _check(len(targets) == 8, f"Expected 8 files (5 scripts + 3 tutorial files), got {len(targets)}")

    for path in targets:
        text = path.read_text(encoding="utf-8")
        for phrase in banned_phrases:
            _check(phrase not in text, f"Banned internal phrase found in {path.name}")
        _check(not overreach_re.search(text), f"Unsealed L7-L9 token found in {path.name}")
