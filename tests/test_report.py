"""Tests for report rendering, scorecard SHA-256, and blind-commit manifests."""

from __future__ import annotations

import json
from pathlib import Path

from chanlun_bench.adapters.reference_baselines import (
    NaiveGlobalSwingBaseline,
    StrictCausalFractalBaseline,
)
from chanlun_bench.canonical import canonical_json_bytes, sha256_hex, verify_blind_commit
from chanlun_bench.causal_harness import evaluate_adapter
from chanlun_bench.dataset_generator import build_canon_edge_cases, build_dataset_document
from chanlun_bench.report import write_report_bundle


def test_report_bundle_digest_and_manifest_verification(tmp_path: Path) -> None:
    fixtures = build_canon_edge_cases()
    dataset_sha = build_dataset_document(fixtures)["dataset_sha256"]
    summaries = [
        evaluate_adapter(StrictCausalFractalBaseline(), fixtures),
        evaluate_adapter(NaiveGlobalSwingBaseline(), fixtures),
    ]

    paths = write_report_bundle(
        output_dir=tmp_path / "report",
        summaries=summaries,
        dataset_sha256=dataset_sha,
        fixture_count=len(fixtures),
        mode="demo",
    )

    assert paths["leaderboard"].exists()
    assert paths["scorecard"].exists()
    assert paths["manifest"].exists()

    scorecard = json.loads(paths["scorecard"].read_text(encoding="utf-8"))
    unsigned = {k: v for k, v in scorecard.items() if k != "scorecard_sha256"}
    assert scorecard["scorecard_sha256"] == sha256_hex(canonical_json_bytes(unsigned))
    assert scorecard["governance"]["LIVE_TRADING_APPROVED"] == "NO"
    assert scorecard["governance"]["real_capital_trades"] == 0
    assert scorecard["governance"]["third_party_scores_fabricated"] is False

    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    assert manifest["schema"] == "CHANPROOF_BLIND_COMMIT_V1"
    commitment = manifest["commitment"]
    assert verify_blind_commit(
        manifest["payload"],
        commitment["salt_hex"],
        commitment["commitment_sha256"],
    )

    markdown = paths["leaderboard"].read_text(encoding="utf-8")
    assert "strict_causal_fractal" in markdown
    assert "naive_global_swing" in markdown
    assert "N/A (run locally)" in markdown
    assert "LIVE_TRADING_APPROVED = NO" in markdown
    assert "real_capital_trades = 0" in markdown
    assert "waditu/czsc" in markdown
    assert "Vespa314/chan.py" in markdown
