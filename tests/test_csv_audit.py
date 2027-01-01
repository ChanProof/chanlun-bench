"""Tests for cross-platform CSV snapshot anti-repaint and look-ahead bias auditing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from chanlun_bench import (
    CsvAuditDefect,
    CsvAuditSummary,
    CsvSignalRow,
    audit_csv_rows,
    audit_csv_snapshots,
    verify_blind_commit,
    write_csv_audit_bundle,
)
from chanlun_bench.canonical import canonical_json_bytes, sha256_hex
from chanlun_bench.cli import main
from chanlun_bench.csv_audit import load_csv_signals, load_demo_csv_sample_specs


def _write_text(path: Path, content: str, encoding: str = "utf-8") -> Path:
    path.write_text(content, encoding=encoding)
    return path


def test_cli_audit_csv_demo_is_deterministic_and_verifiable(tmp_path: Path) -> None:
    out1 = tmp_path / "csv_demo1"
    out2 = tmp_path / "csv_demo2"

    assert main(["audit-csv", "--demo", "--output", str(out1)]) == 0
    assert main(["audit-csv", "--demo", "--output", str(out2)]) == 0

    for fname in ("csv_audit_report.md", "csv_audit_scorecard.json", "blind_commit_manifest.json"):
        assert (out1 / fname).read_bytes() == (out2 / fname).read_bytes()

    scorecard = json.loads((out1 / "csv_audit_scorecard.json").read_text(encoding="utf-8"))
    assert scorecard["schema"] == "chanlun_bench_csv_audit_v1"
    assert scorecard["governance"]["LIVE_TRADING_APPROVED"] == "NO"
    assert scorecard["governance"]["real_capital_trades"] == 0
    assert scorecard["governance"]["synthetic_samples_only"] is True
    unsigned = {k: v for k, v in scorecard.items() if k != "scorecard_sha256"}
    assert scorecard["scorecard_sha256"] == sha256_hex(canonical_json_bytes(unsigned))

    by_name = {item["case_name"]: item for item in scorecard["summaries"]}
    assert by_name["tdx_zig_repaint_demo"]["status"] == "REPAINT_DETECTED"
    assert by_name["tdx_zig_repaint_demo"]["disappeared_signals"] == 1
    assert by_name["tdx_zig_repaint_demo"]["backfilled_signals"] == 1
    assert by_name["tdx_zig_repaint_demo"]["new_post_cutoff_signals"] == 1
    assert by_name["tdx_zig_repaint_demo"]["passed"] is False

    assert by_name["tradingview_pine_lookahead_demo"]["status"] == "REPAINT_DETECTED"
    assert by_name["tradingview_pine_lookahead_demo"]["mutated_signals"] == 1
    assert by_name["tradingview_pine_lookahead_demo"]["backfilled_signals"] == 1
    assert by_name["tradingview_pine_lookahead_demo"]["passed"] is False

    assert by_name["python_causal_clean_demo"]["status"] == "PASS"
    assert by_name["python_causal_clean_demo"]["unchanged_signals"] == 4
    assert by_name["python_causal_clean_demo"]["new_post_cutoff_signals"] == 2
    assert by_name["python_causal_clean_demo"]["overall_repaint_rate"] == 0.0
    assert by_name["python_causal_clean_demo"]["passed"] is True

    manifest = json.loads((out1 / "blind_commit_manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema"] == "CHANPROOF_BLIND_COMMIT_V1"
    assert manifest["non_production_demo_salt"] is True
    assert verify_blind_commit(
        manifest["payload"],
        manifest["commitment"]["salt_hex"],
        manifest["commitment"]["commitment_sha256"],
    )


def test_gbk_and_gb18030_tdx_csv_with_separate_date_time_columns(tmp_path: Path) -> None:
    early = _write_text(
        tmp_path / "tdx_early.csv",
        "日期,时间,代码,买卖点,信号价\n"
        "20260105,09:35,SYNTH_B01,一买,20.00\n"
        "20260106,14:30,SYNTH_B01,一卖,22.50\n",
        encoding="gbk",
    )
    late = _write_text(
        tmp_path / "tdx_late.csv",
        "日期,时间,代码,买卖点,信号价\n"
        "20260105,09:35,SYNTH_B01,一买,20.00\n"
        "20260106,14:30,SYNTH_B01,一卖,22.50\n"
        "20260107,10:00,SYNTH_B01,二买,21.00\n",
        encoding="gb18030",
    )
    summary = audit_csv_snapshots(early, late, platform="auto")
    assert summary.platform == "tdx"
    assert summary.status == "PASS"
    assert summary.passed is True
    assert summary.unchanged_signals == 2
    assert summary.new_post_cutoff_signals == 1
    assert summary.early_csv_sha256 == sha256_hex(early.read_bytes())
    assert summary.late_csv_sha256 == sha256_hex(late.read_bytes())


def test_tradingview_style_csv_detects_mutation_and_backfill(tmp_path: Path) -> None:
    early = _write_text(
        tmp_path / "tv_early.csv",
        "Date/Time,Trade #,Type,Signal,Price USD\n"
        "2026/01/05 10:00,,Entry Long,B1,100.00\n"
        "2026/01/06 11:00,,Exit Long,S1,105.00\n",
    )
    late = _write_text(
        tmp_path / "tv_late.csv",
        "Date/Time,Trade #,Type,Signal,Price USD\n"
        "2026/01/05 10:00,,Entry Long,B1,100.00\n"
        "2026/01/05 15:00,,Entry Long,B2,101.50\n"
        "2026/01/06 11:00,,Exit Long,S2,106.25\n",
    )
    summary = audit_csv_snapshots(early, late, platform="tradingview")
    assert summary.status == "REPAINT_DETECTED"
    assert summary.passed is False
    assert summary.unchanged_signals == 1
    assert summary.mutated_signals == 1
    assert summary.backfilled_signals == 1
    types = {d.defect_type for d in summary.defects}
    assert types == {"mutated_signal", "backfilled_signal"}


def test_signal_id_matching_shift_with_mutation_and_causal_violation(tmp_path: Path) -> None:
    early = _write_text(
        tmp_path / "py_early.csv",
        "timestamp,signal_id,kind,price,confirm_ts\n"
        "2026-01-05T10:00:00Z,ID-1,B1,50.0,2026-01-05T10:05:00Z\n"
        "2026-01-06T10:00:00Z,ID-2,S1,55.0,2026-01-06T10:05:00Z\n"
        "2026-01-07T10:00:00Z,ID-3,B2,52.0,2026-01-07T10:05:00Z\n"
        "2026-01-08T10:00:00Z,ID-4,S2,58.0,2026-01-08T10:05:00Z\n",
    )
    late = _write_text(
        tmp_path / "py_late.csv",
        "timestamp,signal_id,kind,price,confirm_ts\n"
        # ID-1 shifted AND mutated kind/price
        "2026-01-05T11:00:00Z,ID-1,S1,51.0,2026-01-05T11:05:00Z\n"
        # ID-2 mutated price only
        "2026-01-06T10:00:00Z,ID-2,S1,56.5,2026-01-06T10:05:00Z\n"
        # ID-3 unchanged but causal_order_violation (confirm_ts < ts)
        "2026-01-07T10:00:00Z,ID-3,B2,52.0,2026-01-07T09:55:00Z\n"
        # ID-4 disappeared; ID-5 backfilled inside window
        "2026-01-06T15:00:00Z,ID-5,B1,53.0,2026-01-06T15:05:00Z\n",
    )
    summary = audit_csv_snapshots(early, late, platform="python")
    assert summary.status == "REPAINT_DETECTED"
    assert summary.passed is False
    assert summary.shifted_signals == 1
    assert summary.mutated_signals == 1
    assert summary.disappeared_signals == 1
    assert summary.backfilled_signals == 1
    assert summary.causal_order_violations == 1

    shift_defect = next(d for d in summary.defects if d.defect_type == "timestamp_shift")
    assert "ts " in shift_defect.details
    assert "kind " in shift_defect.details
    assert "price " in shift_defect.details
    assert shift_defect.signal_id == "ID-1"


def test_empty_window_fails_closed(tmp_path: Path) -> None:
    early = _write_text(
        tmp_path / "e.csv",
        "timestamp,kind,price\n2026-01-10T10:00:00Z,B1,10.0\n",
    )
    late = _write_text(
        tmp_path / "l.csv",
        "timestamp,kind,price\n2026-01-10T10:00:00Z,B1,10.0\n",
    )
    summary = audit_csv_snapshots(early, late, cutoff_ts="2026-01-01T00:00:00Z")
    assert summary.status == "EMPTY_WINDOW"
    assert summary.passed is False
    assert summary.total_early_in_window == 0

    header_only = _write_text(tmp_path / "empty_rows.csv", "timestamp,kind,price\n")
    summary2 = audit_csv_snapshots(header_only, header_only)
    assert summary2.status == "EMPTY_WINDOW"
    assert summary2.passed is False


def test_strict_exit_behavior(tmp_path: Path) -> None:
    # Demo includes 2 failing synthetic pairs -> strict-exit returns 1.
    assert main(["audit-csv", "--demo", "--strict-exit", "--output", str(tmp_path / "fail")]) == 1

    specs = load_demo_csv_sample_specs()
    clean = next(s for s in specs if s["case_name"] == "python_causal_clean_demo")
    rc_pass = main(
        [
            "audit-csv",
            "--early",
            str(clean["early_path"]),
            "--late",
            str(clean["late_path"]),
            "--strict-exit",
            "--output",
            str(tmp_path / "pass"),
        ]
    )
    assert rc_pass == 0


def test_delimiters_unix_epochs_and_column_overrides(tmp_path: Path) -> None:
    # Tab-delimited with UNIX epoch seconds and custom column names.
    tsv_early = _write_text(
        tmp_path / "early.tsv",
        "bar_epoch\tsig_label\texec_px\tlock_epoch\n"
        "1767607200\tBUY\t100.0\t1767607500\n"
        "1767693600\tSELL\t105.0\t1767693900\n",
    )
    tsv_late = _write_text(
        tmp_path / "late.tsv",
        "bar_epoch\tsig_label\texec_px\tlock_epoch\n"
        "1767607200000\tBUY\t100.0\t1767607500000\n"
        "1767693600000\tSELL\t105.0\t1767693900000\n",
    )
    summary_tsv = audit_csv_snapshots(
        tsv_early,
        tsv_late,
        ts_col="bar_epoch",
        kind_col="sig_label",
        price_col="exec_px",
        confirm_ts_col="lock_epoch",
    )
    assert summary_tsv.status == "PASS"
    assert summary_tsv.unchanged_signals == 2

    # Semicolon-delimited with price_tol handling.
    semi_early = _write_text(
        tmp_path / "early.csv",
        "ts;signal;price\n2026-01-05 10:00;B1;10.0000\n",
    )
    semi_late = _write_text(
        tmp_path / "late.csv",
        "ts;signal;price\n2026-01-05 10:00;B1;10.0005\n",
    )
    assert audit_csv_snapshots(semi_early, semi_late, price_tol=1e-4).passed is False
    assert audit_csv_snapshots(semi_early, semi_late, price_tol=1e-3).passed is True


def test_invalid_inputs_and_salt_return_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = _write_text(tmp_path / "good.csv", "timestamp,kind,price\n2026-01-05T10:00:00Z,B1,10\n")
    bad_cols = _write_text(tmp_path / "bad_cols.csv", "foo,bar,baz\n1,2,3\n")
    bad_price = _write_text(tmp_path / "bad_price.csv", "timestamp,kind,price\n2026-01-05,B1,not_num\n")

    assert main(["audit-csv", "--early", str(good), "--output", str(tmp_path / "o1")]) == 2
    assert "--late is required" in capsys.readouterr().err

    assert main(["audit-csv", "--demo", "--late", str(good), "--output", str(tmp_path / "o2")]) == 2
    assert "--late cannot be used" in capsys.readouterr().err

    assert (
        main(
            [
                "audit-csv",
                "--early",
                str(bad_cols),
                "--late",
                str(good),
                "--output",
                str(tmp_path / "o3"),
            ]
        )
        == 2
    )
    assert "Missing required" in capsys.readouterr().err

    assert (
        main(
            [
                "audit-csv",
                "--early",
                str(bad_price),
                "--late",
                str(good),
                "--output",
                str(tmp_path / "o4"),
            ]
        )
        == 2
    )
    assert "Invalid numeric price" in capsys.readouterr().err

    assert (
        main(["audit-csv", "--demo", "--salt-hex", "invalid_salt", "--output", str(tmp_path / "o5")])
        == 2
    )
    assert "64 hex chars" in capsys.readouterr().err

    with pytest.raises(ValueError, match="CSV file is empty"):
        load_csv_signals(_write_text(tmp_path / "empty.csv", "   \n"))


def test_audit_csv_rows_and_dataclass_to_dict(tmp_path: Path) -> None:
    early_rows = [
        CsvSignalRow(ts="2026-01-05T10:00:00Z", kind="B1", price=10.0, row_number=2),
    ]
    late_rows = [
        CsvSignalRow(ts="2026-01-05T10:00:00Z", kind="B1", price=10.0, row_number=2),
    ]
    assert early_rows[0].to_dict()["kind"] == "B1"

    summary = audit_csv_rows(early_rows, late_rows, case_name="unit_clean")
    assert isinstance(summary, CsvAuditSummary)
    assert summary.to_dict()["status"] == "PASS"

    defect = CsvAuditDefect(
        defect_type="disappeared_signal",
        ts="2026-01-05T10:00:00Z",
        signal_id=None,
        symbol=None,
        early_kind="B1",
        late_kind=None,
        early_price=10.0,
        late_price=None,
        details="sample",
    )
    assert defect.to_dict()["defect_type"] == "disappeared_signal"

    custom_salt = "ab" * 32
    paths = write_csv_audit_bundle(tmp_path / "bundle", [summary], mode="standard", salt_hex=custom_salt)
    manifest = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    assert manifest["non_production_demo_salt"] is False
    assert manifest["commitment"]["salt_hex"] == custom_salt
    assert verify_blind_commit(
        manifest["payload"],
        custom_salt,
        manifest["commitment"]["commitment_sha256"],
    )
