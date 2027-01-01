# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Report rendering: Markdown leaderboard, canonical JSON scorecard, blind-commit manifest."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from chanlun_bench.canonical import (
    canonical_json_bytes,
    compute_blind_commit,
    sha256_hex,
)
from chanlun_bench.models import AdapterSummary

DEMO_SALT_HEX = "00" * 31 + "01"
SCORECARD_SCHEMA = "chanlun_bench_scorecard_v1"
MANIFEST_SCHEMA = "CHANPROOF_BLIND_COMMIT_V1"


def _fmt_pct(rate: float) -> str:
    return f"{rate * 100.0:.2f}%"


def build_scorecard(
    summaries: list[AdapterSummary],
    dataset_sha256: str,
    fixture_count: int,
    mode: str = "standard",
) -> dict[str, Any]:
    """Build a canonical JSON-ready scorecard dictionary with embedded SHA-256."""
    unsigned_scorecard: dict[str, Any] = {
        "schema": SCORECARD_SCHEMA,
        "mode": mode,
        "governance": {
            "LIVE_TRADING_APPROVED": "NO",
            "real_capital_trades": 0,
            "synthetic_dataset_only": True,
            "third_party_scores_fabricated": False,
        },
        "dataset": {
            "schema": "chanlun_bench_canon_edge_cases_v1",
            "fixture_count": fixture_count,
            "dataset_sha256": dataset_sha256,
        },
        "adapters": [summary.to_dict() for summary in summaries],
    }
    digest = sha256_hex(canonical_json_bytes(unsigned_scorecard))
    return {
        **unsigned_scorecard,
        "scorecard_sha256": digest,
    }


def build_blind_commit_manifest(
    scorecard: dict[str, Any],
    salt_hex: str | None = None,
    mode: str = "standard",
) -> dict[str, Any]:
    """Build a CHANPROOF_BLIND_COMMIT_V1 manifest committing the scorecard summary."""
    compact_payload: dict[str, Any] = {
        "schema": scorecard["schema"],
        "mode": scorecard["mode"],
        "governance": scorecard["governance"],
        "dataset": scorecard["dataset"],
        "scorecard_sha256": scorecard["scorecard_sha256"],
        "adapter_metrics": [
            {
                "adapter_name": item["adapter_name"],
                "adapter_role": item["adapter_role"],
                "cases_evaluated": item["cases_evaluated"],
                "cases_passed": item["cases_passed"],
                "total_emitted_signals": item["total_emitted_signals"],
                "retroactive_repaint_rate": item["retroactive_repaint_rate"],
                "disappeared_signal_rate": item["disappeared_signal_rate"],
                "timestamp_shift_rate": item["timestamp_shift_rate"],
                "prefix_vs_full_divergence": item["prefix_vs_full_divergence"],
                "future_index_leak_count": item["future_index_leak_count"],
            }
            for item in scorecard["adapters"]
        ],
    }
    effective_salt = salt_hex if salt_hex is not None else (DEMO_SALT_HEX if mode == "demo" else None)
    commitment = compute_blind_commit(compact_payload, salt_hex=effective_salt)
    return {
        "schema": MANIFEST_SCHEMA,
        "mode": mode,
        "non_production_demo_salt": mode == "demo" and salt_hex is None,
        "governance": {
            "LIVE_TRADING_APPROVED": "NO",
            "real_capital_trades": 0,
        },
        "commitment": commitment,
        "payload": compact_payload,
    }


def render_leaderboard_markdown(scorecard: dict[str, Any], manifest: dict[str, Any]) -> str:
    """Render a transparent Markdown leaderboard and category summary table."""
    lines: list[str] = [
        "# chanlun-bench Causal Replay Leaderboard",
        "",
        "> Governance status: `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0` · Synthetic fixtures only.",
        "",
        f"- **Dataset SHA-256**: `{scorecard['dataset']['dataset_sha256']}` ({scorecard['dataset']['fixture_count']} fixtures)",
        f"- **Scorecard SHA-256**: `{scorecard['scorecard_sha256']}`",
        f"- **Blind Commit (`CHANPROOF_BLIND_COMMIT_V1`)**: `{manifest['commitment']['commitment_sha256']}`",
        f"- **Run Mode**: `{scorecard['mode']}`",
        "",
        "## Executed Results",
        "",
        "| Adapter | Role | Cases Passed | Emitted Signals | Retroactive Repaint | Disappeared Signal | Timestamp Shift | Prefix vs Full Divergence | Future Leaks |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    executed_names: set[str] = set()
    for adapter in scorecard["adapters"]:
        executed_names.add(adapter["adapter_name"])
        lines.append(
            "| `{name}` | `{role}` | {passed}/{total} | {emitted} | {repaint} | {disapp} | {shift} | {div} | {leaks} |".format(
                name=adapter["adapter_name"],
                role=adapter["adapter_role"],
                passed=adapter["cases_passed"],
                total=adapter["cases_evaluated"],
                emitted=adapter["total_emitted_signals"],
                repaint=_fmt_pct(adapter["retroactive_repaint_rate"]),
                disapp=_fmt_pct(adapter["disappeared_signal_rate"]),
                shift=_fmt_pct(adapter["timestamp_shift_rate"]),
                div=_fmt_pct(adapter["prefix_vs_full_divergence"]),
                leaks=adapter["future_index_leak_count"],
            )
        )

    optional_rows = [
        ("czsc", "waditu/czsc", "pip install czsc && chanlun-bench run --adapter czsc"),
        (
            "chanpy",
            "Vespa314/chan.py",
            "pip install git+https://github.com/Vespa314/chan.py.git && chanlun-bench run --adapter chanpy",
        ),
    ]
    missing_optional = [row for row in optional_rows if row[0] not in executed_names]
    if missing_optional:
        lines.extend(
            [
                "",
                "## Optional Third-Party Adapters (Not Executed in This Run)",
                "",
                "No third-party scores are fabricated or hardcoded. Run locally to measure your installed version:",
                "",
                "| Adapter | Upstream Project | Status | Reproducible Local Command |",
                "| --- | --- | --- | --- |",
            ]
        )
        for name, upstream, cmd in missing_optional:
            lines.append(f"| `{name}` | `{upstream}` | N/A (run locally) | `{cmd}` |")

    lines.extend(["", "## Per-Category Breakdown", ""])
    for adapter in scorecard["adapters"]:
        lines.append(f"### `{adapter['adapter_name']}`")
        lines.append("")
        lines.append(
            "| Category | Passed | Emitted | Repaint Rate | Disappeared Rate | Shift Rate | Divergence |"
        )
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for cat, stats in adapter["category_breakdown"].items():
            lines.append(
                "| `{cat}` | {passed}/{cases} | {emitted} | {repaint} | {disapp} | {shift} | {div} |".format(
                    cat=cat,
                    passed=stats["cases_passed"],
                    cases=stats["cases"],
                    emitted=stats["total_emitted_signals"],
                    repaint=_fmt_pct(stats["retroactive_repaint_rate"]),
                    disapp=_fmt_pct(stats["disappeared_signal_rate"]),
                    shift=_fmt_pct(stats["timestamp_shift_rate"]),
                    div=_fmt_pct(stats["prefix_vs_full_divergence"]),
                )
            )
        lines.append("")

    lines.extend(
        [
            "## Reproducibility Note",
            "",
            "Verify the commitment offline with:",
            "",
            "```text",
            'SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))',
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_report_bundle(
    output_dir: Path,
    summaries: list[AdapterSummary],
    dataset_sha256: str,
    fixture_count: int,
    mode: str = "standard",
    salt_hex: str | None = None,
) -> dict[str, Path]:
    """Write leaderboard.md, scorecard.json, and blind_commit_manifest.json."""
    output_dir.mkdir(parents=True, exist_ok=True)
    scorecard = build_scorecard(
        summaries=summaries,
        dataset_sha256=dataset_sha256,
        fixture_count=fixture_count,
        mode=mode,
    )
    manifest = build_blind_commit_manifest(
        scorecard=scorecard,
        salt_hex=salt_hex,
        mode=mode,
    )
    markdown = render_leaderboard_markdown(scorecard, manifest)

    leaderboard_path = output_dir / "leaderboard.md"
    scorecard_path = output_dir / "scorecard.json"
    manifest_path = output_dir / "blind_commit_manifest.json"

    leaderboard_path.write_text(markdown, encoding="utf-8")
    scorecard_path.write_text(
        json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return {
        "leaderboard": leaderboard_path,
        "scorecard": scorecard_path,
        "manifest": manifest_path,
    }
