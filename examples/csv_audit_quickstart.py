# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Minimal example: audit exported CSV signal snapshots for repainting and look-ahead bias."""

from __future__ import annotations

from chanlun_bench.csv_audit import audit_csv_snapshots, load_demo_csv_sample_specs


def main() -> None:
    for spec in load_demo_csv_sample_specs():
        summary = audit_csv_snapshots(
            spec["early_path"],
            spec["late_path"],
            platform=spec["platform"],
            case_name=spec["case_name"],
        )
        print(
            f"[{summary.status}] {summary.case_name} ({summary.platform}): "
            f"unchanged={summary.unchanged_signals}/{summary.total_early_in_window} "
            f"disappeared={summary.disappeared_signals} "
            f"backfilled={summary.backfilled_signals} "
            f"shifted={summary.shifted_signals} "
            f"mutated={summary.mutated_signals} "
            f"causal={summary.causal_order_violations} "
            f"post_cutoff={summary.new_post_cutoff_signals} "
            f"repaint={summary.overall_repaint_rate * 100.0:.2f}%"
        )


if __name__ == "__main__":
    main()
