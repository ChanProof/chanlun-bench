# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Command-line interface for chanlun-bench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from chanlun_bench.adapters import (
    AdapterUnavailableError,
    get_adapter,
    list_adapters,
)
from chanlun_bench.causal_harness import evaluate_adapter
from chanlun_bench.csv_audit import (
    SUPPORTED_PLATFORMS,
    audit_csv_snapshots,
    load_demo_csv_sample_specs,
    write_csv_audit_bundle,
)
from chanlun_bench.dataset_generator import (
    default_dataset_path,
    load_dataset,
    write_dataset,
)
from chanlun_bench.report import write_report_bundle


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chanlun-bench",
        description=(
            "Open-source causal replay (bars[:k+1]) look-ahead bias benchmark and "
            "108-lesson canon edge-case suite for ChanLun engines."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run causal replay benchmark")
    group = run_parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--demo",
        action="store_true",
        help="Run built-in reference baselines (strict_causal_fractal & naive_global_swing).",
    )
    group.add_argument(
        "--adapter",
        type=str,
        help="Run a single named adapter (e.g. strict_causal_fractal, naive_global_swing, czsc, chanpy).",
    )
    run_parser.add_argument(
        "--dataset",
        type=Path,
        default=None,
        help="Optional path to dataset JSON (defaults to bundled canon_edge_cases_v1.json).",
    )
    run_parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/demo_report"),
        help="Directory for leaderboard.md, scorecard.json, and blind_commit_manifest.json.",
    )
    run_parser.add_argument(
        "--salt-hex",
        type=str,
        default=None,
        help="Optional 64-char hex string (32-byte salt) for CHANPROOF_BLIND_COMMIT_V1.",
    )

    gen_parser = subparsers.add_parser(
        "generate-dataset",
        help="Deterministically regenerate datasets/canon_edge_cases_v1.json",
    )
    gen_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Target path for generated JSON (defaults to datasets/canon_edge_cases_v1.json).",
    )

    subparsers.add_parser("list-adapters", help="List registered adapters and availability")

    csv_parser = subparsers.add_parser(
        "audit-csv",
        help="Audit early vs late exported CSV signal snapshots for repainting and look-ahead bias",
    )
    csv_mode = csv_parser.add_mutually_exclusive_group(required=True)
    csv_mode.add_argument(
        "--demo",
        action="store_true",
        help="Run all three bundled synthetic CSV snapshot pairs (TDX, TradingView, Python).",
    )
    csv_mode.add_argument(
        "--early",
        type=Path,
        default=None,
        help="Path to the earlier exported signal CSV snapshot.",
    )
    csv_parser.add_argument(
        "--late",
        type=Path,
        default=None,
        help="Path to the later exported signal CSV snapshot (required with --early).",
    )
    csv_parser.add_argument(
        "--platform",
        choices=SUPPORTED_PLATFORMS,
        default="auto",
        help="Column normalization profile (default: auto).",
    )
    csv_parser.add_argument(
        "--cutoff",
        type=str,
        default=None,
        help="Optional cutoff timestamp (defaults to max timestamp in early CSV).",
    )
    csv_parser.add_argument(
        "--price-tol",
        type=float,
        default=1e-6,
        help="Absolute price tolerance for matching signals (default: 1e-6).",
    )
    csv_parser.add_argument("--ts-col", type=str, default=None, help="Explicit timestamp column name.")
    csv_parser.add_argument("--kind-col", type=str, default=None, help="Explicit signal/kind column name.")
    csv_parser.add_argument("--price-col", type=str, default=None, help="Explicit price column name.")
    csv_parser.add_argument("--id-col", type=str, default=None, help="Explicit signal_id column name.")
    csv_parser.add_argument(
        "--confirm-ts-col",
        type=str,
        default=None,
        help="Explicit confirm_ts / birth_ts column name.",
    )
    csv_parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/csv_audit"),
        help="Directory for csv_audit_report.md, csv_audit_scorecard.json, and blind_commit_manifest.json.",
    )
    csv_parser.add_argument(
        "--salt-hex",
        type=str,
        default=None,
        help="Optional 64-char hex string (32-byte salt) for CHANPROOF_BLIND_COMMIT_V1.",
    )
    csv_parser.add_argument(
        "--strict-exit",
        action="store_true",
        help="Return exit code 1 if any audited snapshot pair fails anti-repaint checks.",
    )
    return parser


def _cmd_run(args: argparse.Namespace) -> int:
    dataset_path = args.dataset if args.dataset is not None else default_dataset_path()
    fixtures, dataset_sha = load_dataset(dataset_path)

    if args.demo:
        adapter_names = ["strict_causal_fractal", "naive_global_swing"]
        mode = "demo"
    else:
        adapter_names = [args.adapter]
        mode = "standard"

    summaries = []
    for name in adapter_names:
        try:
            adapter = get_adapter(name)
        except AdapterUnavailableError as exc:
            print(f"[chanlun-bench] {exc}", file=sys.stderr)
            return 2
        except ValueError as exc:
            print(f"[chanlun-bench] Error: {exc}", file=sys.stderr)
            return 2
        summaries.append(evaluate_adapter(adapter, fixtures))

    try:
        paths = write_report_bundle(
            output_dir=args.output,
            summaries=summaries,
            dataset_sha256=dataset_sha,
            fixture_count=len(fixtures),
            mode=mode,
            salt_hex=args.salt_hex,
        )
    except ValueError as exc:
        print(f"[chanlun-bench] Error: {exc}", file=sys.stderr)
        return 2

    scorecard = json.loads(paths["scorecard"].read_text(encoding="utf-8"))
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    print(f"chanlun-bench completed ({mode} mode, {len(fixtures)} fixtures)")
    for item in summaries:
        print(
            f"  - {item.adapter_name}: passed={item.cases_passed}/{item.cases_evaluated} "
            f"signals={item.total_emitted_signals} "
            f"repaint={item.retroactive_repaint_rate * 100.0:.2f}% "
            f"disappeared={item.disappeared_signal_rate * 100.0:.2f}% "
            f"shift={item.timestamp_shift_rate * 100.0:.2f}% "
            f"divergence={item.prefix_vs_full_divergence * 100.0:.2f}% "
            f"leaks={item.future_index_leak_count}"
        )
    print(f"  dataset_sha256:    {dataset_sha}")
    print(f"  scorecard_sha256:  {scorecard['scorecard_sha256']}")
    print(f"  commitment_sha256: {manifest['commitment']['commitment_sha256']}")
    print(f"  leaderboard:       {paths['leaderboard']}")
    print(f"  scorecard:         {paths['scorecard']}")
    print(f"  manifest:          {paths['manifest']}")
    return 0


def _cmd_generate_dataset(args: argparse.Namespace) -> int:
    target = args.output if args.output is not None else default_dataset_path()
    doc = write_dataset(target)
    print(
        f"Generated {doc['fixture_count']} fixtures across {len(doc['categories'])} categories "
        f"at {target}"
    )
    print(f"dataset_sha256: {doc['dataset_sha256']}")
    return 0


def _cmd_list_adapters() -> int:
    rows = list_adapters()
    for row in rows:
        status = "available" if row["available"] else "not installed"
        print(f"- {row['name']} [{status}] ({row['role']}) — {row['package']}")
        print(f"    install: {row['install_cmd']}")
        print(f"    run:     {row['run_cmd']}")
    return 0


def _cmd_audit_csv(args: argparse.Namespace) -> int:
    if args.demo:
        if args.late is not None:
            print("[chanlun-bench] Error: --late cannot be used with --demo.", file=sys.stderr)
            return 2
        mode = "demo"
        specs = load_demo_csv_sample_specs()
    else:
        if args.late is None:
            print("[chanlun-bench] Error: --late is required when using --early.", file=sys.stderr)
            return 2
        mode = "standard"
        specs = [
            {
                "case_name": f"{args.early.stem}_vs_{args.late.stem}",
                "platform": args.platform,
                "early_path": args.early,
                "late_path": args.late,
            }
        ]

    summaries = []
    try:
        for spec in specs:
            summaries.append(
                audit_csv_snapshots(
                    spec["early_path"],
                    spec["late_path"],
                    platform=spec["platform"],
                    cutoff_ts=args.cutoff,
                    price_tol=args.price_tol,
                    ts_col=args.ts_col,
                    kind_col=args.kind_col,
                    price_col=args.price_col,
                    id_col=args.id_col,
                    confirm_ts_col=args.confirm_ts_col,
                    case_name=spec["case_name"],
                )
            )
        paths = write_csv_audit_bundle(
            args.output,
            summaries,
            mode=mode,
            salt_hex=args.salt_hex,
        )
    except ValueError as exc:
        print(f"[chanlun-bench] Error: {exc}", file=sys.stderr)
        return 2

    scorecard = json.loads(paths["scorecard"].read_text(encoding="utf-8"))
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    print(f"chanlun-bench audit-csv completed ({mode} mode, {len(summaries)} pair(s))")
    for item in summaries:
        print(
            f"  - {item.case_name} [{item.platform}] status={item.status} "
            f"window={item.total_early_in_window}/{item.total_late_in_window} "
            f"unchanged={item.unchanged_signals} "
            f"disappeared={item.disappeared_signals} "
            f"backfilled={item.backfilled_signals} "
            f"shifted={item.shifted_signals} "
            f"mutated={item.mutated_signals} "
            f"causal_violations={item.causal_order_violations} "
            f"post_cutoff={item.new_post_cutoff_signals} "
            f"repaint={item.overall_repaint_rate * 100.0:.2f}%"
        )
    print(f"  scorecard_sha256:  {scorecard['scorecard_sha256']}")
    print(f"  commitment_sha256: {manifest['commitment']['commitment_sha256']}")
    print(f"  report:            {paths['report']}")
    print(f"  scorecard:         {paths['scorecard']}")
    print(f"  manifest:          {paths['manifest']}")

    if args.strict_exit and any(not item.passed for item in summaries):
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "run":
        return _cmd_run(args)
    if args.command == "generate-dataset":
        return _cmd_generate_dataset(args)
    if args.command == "list-adapters":
        return _cmd_list_adapters()
    if args.command == "audit-csv":
        return _cmd_audit_csv(args)
    parser.error(f"Unhandled command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
