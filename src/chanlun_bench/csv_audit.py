# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Cross-platform CSV snapshot anti-repaint and look-ahead bias audit module.

Compares an earlier exported signal CSV against a later exported signal CSV up to
a deterministic cutoff timestamp (defaulting to the maximum timestamp observed in
the early snapshot). Supports Tongdaxin (TDX), TradingView, and Python strategy
exports using Python standard library modules only.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from chanlun_bench.canonical import (
    canonical_json_bytes,
    compute_blind_commit,
    sha256_hex,
)
from chanlun_bench.report import DEMO_SALT_HEX, MANIFEST_SCHEMA

CSV_AUDIT_SCORECARD_SCHEMA = "chanlun_bench_csv_audit_v1"
SUPPORTED_PLATFORMS = ("auto", "tdx", "tradingview", "python")
_CANDIDATE_ENCODINGS = ("utf-8-sig", "utf-8", "gb18030", "gbk")
_CANDIDATE_DELIMITERS = (",", "\t", ";")

_TS_ALIASES: tuple[str, ...] = (
    "timestamp",
    "ts",
    "datetime",
    "date/time",
    "time",
    "date",
    "dt",
    "bar_time",
    "bar_ts",
    "时间",
    "日期",
    "信号时间",
    "k线时间",
)
_DATE_PAIR_ALIASES = frozenset({"date", "日期"})
_TIME_PAIR_ALIASES = frozenset({"time", "时间"})

_KIND_ALIASES: tuple[str, ...] = (
    "kind",
    "signal",
    "type",
    "action",
    "side",
    "direction",
    "label",
    "信号",
    "类型",
    "方向",
    "买卖点",
    "形态",
)
_PRICE_ALIASES: tuple[str, ...] = (
    "price",
    "signal_price",
    "price usd",
    "close",
    "价格",
    "信号价",
    "收盘价",
)
_ID_ALIASES: tuple[str, ...] = (
    "signal_id",
    "id",
    "sig_id",
    "trade #",
    "信号id",
    "编号",
)
_CONFIRM_TS_ALIASES: tuple[str, ...] = (
    "confirm_ts",
    "birth_ts",
    "confirm_time",
    "确认时间",
    "锁定时间",
)
_SYMBOL_ALIASES: tuple[str, ...] = (
    "symbol",
    "code",
    "ticker",
    "标的",
    "代码",
)

_WHITESPACE_RE = re.compile(r"\s+")
_DIGITS_ONLY_RE = re.compile(r"^\d+(?:\.\d+)?$")
_DATETIME_FORMATS: tuple[str, ...] = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
    "%Y.%m.%d %H:%M:%S",
    "%Y.%m.%d %H:%M",
    "%Y.%m.%d",
    "%Y-%m-%d %H%M",
    "%Y/%m/%d %H%M",
    "%Y-%m-%d %H%M%S",
    "%Y/%m/%d %H%M%S",
    "%Y%m%d %H:%M:%S",
    "%Y%m%d %H:%M",
    "%Y%m%d %H%M%S",
    "%Y%m%d %H%M",
)


@dataclass(frozen=True)
class CsvSignalRow:
    """Normalized signal record loaded from a CSV snapshot."""

    ts: str
    kind: str
    price: float
    row_number: int
    signal_id: str | None = None
    confirm_ts: str | None = None
    symbol: str | None = None
    raw_ts: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ts": self.ts,
            "kind": self.kind,
            "price": round(float(self.price), 6),
            "row_number": self.row_number,
            "signal_id": self.signal_id,
            "confirm_ts": self.confirm_ts,
            "symbol": self.symbol,
            "raw_ts": self.raw_ts,
        }


@dataclass(frozen=True)
class CsvAuditDefect:
    """One detected anti-repaint or causal-ordering defect."""

    defect_type: str
    ts: str
    signal_id: str | None
    symbol: str | None
    early_kind: str | None
    late_kind: str | None
    early_price: float | None
    late_price: float | None
    details: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "defect_type": self.defect_type,
            "ts": self.ts,
            "signal_id": self.signal_id,
            "symbol": self.symbol,
            "early_kind": self.early_kind,
            "late_kind": self.late_kind,
            "early_price": None if self.early_price is None else round(float(self.early_price), 6),
            "late_price": None if self.late_price is None else round(float(self.late_price), 6),
            "details": self.details,
        }


@dataclass(frozen=True)
class CsvAuditSummary:
    """Aggregated deterministic audit result for one early/late CSV snapshot pair."""

    case_name: str
    platform: str
    early_file: str
    late_file: str
    early_csv_sha256: str
    late_csv_sha256: str
    cutoff_ts: str | None
    price_tol: float
    total_early_in_window: int
    total_late_in_window: int
    unchanged_signals: int
    disappeared_signals: int
    backfilled_signals: int
    shifted_signals: int
    mutated_signals: int
    causal_order_violations: int
    new_post_cutoff_signals: int
    disappeared_rate: float
    backfill_rate: float
    shift_rate: float
    mutation_rate: float
    overall_repaint_rate: float
    status: str
    passed: bool
    defects: list[CsvAuditDefect] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_name": self.case_name,
            "platform": self.platform,
            "early_file": self.early_file,
            "late_file": self.late_file,
            "early_csv_sha256": self.early_csv_sha256,
            "late_csv_sha256": self.late_csv_sha256,
            "cutoff_ts": self.cutoff_ts,
            "price_tol": self.price_tol,
            "total_early_in_window": self.total_early_in_window,
            "total_late_in_window": self.total_late_in_window,
            "unchanged_signals": self.unchanged_signals,
            "disappeared_signals": self.disappeared_signals,
            "backfilled_signals": self.backfilled_signals,
            "shifted_signals": self.shifted_signals,
            "mutated_signals": self.mutated_signals,
            "causal_order_violations": self.causal_order_violations,
            "new_post_cutoff_signals": self.new_post_cutoff_signals,
            "disappeared_rate": round(self.disappeared_rate, 6),
            "backfill_rate": round(self.backfill_rate, 6),
            "shift_rate": round(self.shift_rate, 6),
            "mutation_rate": round(self.mutation_rate, 6),
            "overall_repaint_rate": round(self.overall_repaint_rate, 6),
            "status": self.status,
            "passed": self.passed,
            "defects": [item.to_dict() for item in self.defects],
        }


def default_csv_samples_dir() -> Path:
    """Return the path to the bundled synthetic CSV sample directory."""
    return Path(__file__).resolve().parent / "data" / "csv_samples"


def load_demo_csv_sample_specs() -> list[dict[str, Any]]:
    """Return metadata for the three bundled synthetic demo CSV snapshot pairs."""
    base = default_csv_samples_dir()
    return [
        {
            "case_name": "tdx_zig_repaint_demo",
            "platform": "tdx",
            "early_path": base / "tdx_zig_repaint_early.csv",
            "late_path": base / "tdx_zig_repaint_late.csv",
            "description": "Synthetic Tongdaxin-style export with 1 disappeared and 1 backfilled signal.",
        },
        {
            "case_name": "tradingview_pine_lookahead_demo",
            "platform": "tradingview",
            "early_path": base / "tradingview_pine_lookahead_early.csv",
            "late_path": base / "tradingview_pine_lookahead_late.csv",
            "description": "Synthetic TradingView-style export with 1 mutated and 1 backfilled signal.",
        },
        {
            "case_name": "python_causal_clean_demo",
            "platform": "python",
            "early_path": base / "python_causal_clean_early.csv",
            "late_path": base / "python_causal_clean_late.csv",
            "description": "Synthetic Python causal export with 100% locked window signals and 2 post-cutoff bars.",
        },
    ]


def _normalize_header(name: str) -> str:
    cleaned = name.lstrip("\ufeff").strip().lower()
    return _WHITESPACE_RE.sub(" ", cleaned)


def _normalize_kind(kind: str) -> str:
    return _WHITESPACE_RE.sub(" ", kind.strip()).upper()


def _format_utc_iso(dt: datetime) -> str:
    utc_dt = dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    if utc_dt.microsecond:
        return utc_dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_timestamp(value: str) -> datetime:
    """Parse common CSV timestamp formats into a timezone-aware UTC datetime."""
    raw = _WHITESPACE_RE.sub(" ", value.strip())
    if not raw:
        raise ValueError("Empty timestamp value.")

    # Pure numeric forms: YYYYMMDD, YYYYMMDDHHMM, YYYYMMDDHHMMSS, or UNIX epoch s/ms.
    if _DIGITS_ONLY_RE.match(raw):
        if "." not in raw and len(raw) == 8:
            try:
                return datetime.strptime(raw, "%Y%m%d").replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise ValueError(f"Invalid YYYYMMDD timestamp: {value!r}") from exc
        if "." not in raw and len(raw) == 12:
            try:
                return datetime.strptime(raw, "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise ValueError(f"Invalid YYYYMMDDHHMM timestamp: {value!r}") from exc
        if "." not in raw and len(raw) == 14:
            try:
                return datetime.strptime(raw, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
            except ValueError as exc:
                raise ValueError(f"Invalid YYYYMMDDHHMMSS timestamp: {value!r}") from exc
        epoch_val = float(raw)
        if not math.isfinite(epoch_val):
            raise ValueError(f"Non-finite epoch timestamp: {value!r}")
        if abs(epoch_val) >= 1e12:
            epoch_val /= 1000.0
        try:
            return datetime.fromtimestamp(epoch_val, tz=timezone.utc)
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError(f"Out-of-range epoch timestamp: {value!r}") from exc

    # ISO-8601 (handle trailing Z for Python 3.10 compatibility).
    iso_candidate = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        parsed = datetime.fromisoformat(iso_candidate)
        return (
            parsed.astimezone(timezone.utc)
            if parsed.tzinfo is not None
            else parsed.replace(tzinfo=timezone.utc)
        )
    except ValueError:
        pass

    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    raise ValueError(
        f"Unparseable timestamp {value!r}. Supported formats include ISO-8601, "
        "YYYY/MM/DD HH:MM, YYYY-MM-DD HH:MM:SS, YYYYMMDD, and UNIX epoch seconds/ms."
    )


def _decode_csv_bytes(raw_bytes: bytes, source_label: str) -> str:
    if not raw_bytes or not raw_bytes.strip():
        raise ValueError(f"CSV file is empty: {source_label}")
    for enc in _CANDIDATE_ENCODINGS:
        try:
            text = raw_bytes.decode(enc)
            if not text.strip():
                raise ValueError(f"CSV file is empty: {source_label}")
            return text
        except UnicodeDecodeError:
            continue
    raise ValueError(
        f"Failed to decode CSV file {source_label} using encodings {_CANDIDATE_ENCODINGS}."
    )


def _detect_delimiter(text: str) -> str:
    sample_lines = [line for line in text.splitlines() if line.strip()][:5]
    if not sample_lines:
        raise ValueError("CSV file contains no non-empty lines.")
    header = sample_lines[0]
    best_delim = ","
    best_score = (-1, -1)
    for delim in _CANDIDATE_DELIMITERS:
        cols = [len(next(csv.reader([line], delimiter=delim))) for line in sample_lines]
        header_cols = cols[0]
        if header_cols < 2:
            continue
        consistent = 1 if len(set(cols)) == 1 else 0
        # Reward consistent multi-column rows, then raw column count.
        score = (consistent, header_cols)
        if score > best_score:
            best_score = score
            best_delim = delim
    if best_score[1] < 2:
        raise ValueError(
            f"Could not detect a valid CSV delimiter (',', tab, or ';') from header line: {header!r}"
        )
    return best_delim


def _validate_platform(platform: str) -> str:
    normalized = platform.strip().lower()
    if normalized not in SUPPORTED_PLATFORMS:
        raise ValueError(
            f"Unsupported platform {platform!r}. Expected one of {SUPPORTED_PLATFORMS}."
        )
    return normalized


def _resolve_header_index(
    norm_headers: list[str],
    raw_headers: list[str],
    aliases: tuple[str, ...],
    override: str | None,
    field_name: str,
    required: bool,
    source_label: str,
) -> int | None:
    if override is not None:
        target = _normalize_header(override)
        if target not in norm_headers:
            raise ValueError(
                f"Column override {override!r} for '{field_name}' not found in {source_label}. "
                f"Available headers: {raw_headers}"
            )
        return norm_headers.index(target)
    for alias in aliases:
        if alias in norm_headers:
            return norm_headers.index(alias)
    if required:
        raise ValueError(
            f"Missing required '{field_name}' column in {source_label}. "
            f"Found headers: {raw_headers}. Expected one of {list(aliases)} "
            f"or specify an explicit column override."
        )
    return None


def _detect_platform_label(norm_headers: list[str], requested: str) -> str:
    if requested != "auto":
        return requested
    header_set = set(norm_headers)
    if header_set & {"日期", "信号", "价格", "买卖点", "信号价"}:
        return "tdx"
    if header_set & {"date/time", "price usd", "trade #"}:
        return "tradingview"
    if header_set & {"signal_id", "confirm_ts", "birth_ts"}:
        return "python"
    return "auto"


def _parse_price(raw_value: str, row_number: int, source_label: str) -> float:
    cleaned = raw_value.strip().replace(",", "")
    if not cleaned:
        raise ValueError(f"Empty price at row {row_number} in {source_label}.")
    try:
        price = float(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Invalid numeric price {raw_value!r} at row {row_number} in {source_label}."
        ) from exc
    if not math.isfinite(price):
        raise ValueError(
            f"Non-finite price {raw_value!r} at row {row_number} in {source_label}."
        )
    return price


def load_csv_signals(
    path: Path | str,
    *,
    platform: str = "auto",
    ts_col: str | None = None,
    kind_col: str | None = None,
    price_col: str | None = None,
    id_col: str | None = None,
    confirm_ts_col: str | None = None,
) -> tuple[list[CsvSignalRow], str, str]:
    """Load and normalize signal rows from a CSV file.

    Returns:
        (rows, raw_file_sha256, detected_platform)
    """
    requested_platform = _validate_platform(platform)
    csv_path = Path(path)
    if not csv_path.is_file():
        raise ValueError(f"CSV file not found: {csv_path}")

    raw_bytes = csv_path.read_bytes()
    file_sha = sha256_hex(raw_bytes)
    source_label = csv_path.name
    text = _decode_csv_bytes(raw_bytes, source_label)
    delimiter = _detect_delimiter(text)

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    raw_headers: list[str] | None = None
    header_row_number = 0
    for idx, row in enumerate(reader, start=1):
        if not row or not any(cell.strip() for cell in row):
            continue
        raw_headers = [cell.lstrip("\ufeff").strip() for cell in row]
        header_row_number = idx
        break

    if not raw_headers:
        raise ValueError(f"CSV file {source_label} contains no header row.")

    norm_headers = [_normalize_header(h) for h in raw_headers]
    detected_platform = _detect_platform_label(norm_headers, requested_platform)

    # Support combining separate Date + Time (or 日期 + 时间) columns automatically.
    date_pair_idx: int | None = None
    time_pair_idx: int | None = None
    ts_idx: int | None = None
    if ts_col is None:
        date_candidates = [i for i, h in enumerate(norm_headers) if h in _DATE_PAIR_ALIASES]
        time_candidates = [i for i, h in enumerate(norm_headers) if h in _TIME_PAIR_ALIASES]
        if date_candidates and time_candidates:
            date_pair_idx = date_candidates[0]
            time_pair_idx = time_candidates[0]
        else:
            ts_idx = _resolve_header_index(
                norm_headers, raw_headers, _TS_ALIASES, None, "timestamp", True, source_label
            )
    else:
        ts_idx = _resolve_header_index(
            norm_headers, raw_headers, _TS_ALIASES, ts_col, "timestamp", True, source_label
        )

    kind_idx = _resolve_header_index(
        norm_headers, raw_headers, _KIND_ALIASES, kind_col, "kind", True, source_label
    )
    price_idx = _resolve_header_index(
        norm_headers, raw_headers, _PRICE_ALIASES, price_col, "price", True, source_label
    )
    id_idx = _resolve_header_index(
        norm_headers, raw_headers, _ID_ALIASES, id_col, "signal_id", False, source_label
    )
    confirm_idx = _resolve_header_index(
        norm_headers,
        raw_headers,
        _CONFIRM_TS_ALIASES,
        confirm_ts_col,
        "confirm_ts",
        False,
        source_label,
    )
    symbol_idx = _resolve_header_index(
        norm_headers, raw_headers, _SYMBOL_ALIASES, None, "symbol", False, source_label
    )

    assert kind_idx is not None and price_idx is not None
    rows: list[CsvSignalRow] = []

    for row_number, row in enumerate(reader, start=header_row_number + 1):
        if not row or not any(cell.strip() for cell in row):
            continue
        if len(row) < len(raw_headers):
            raise ValueError(
                f"Malformed CSV row {row_number} in {source_label}: expected at least "
                f"{len(raw_headers)} columns, got {len(row)}."
            )

        if date_pair_idx is not None and time_pair_idx is not None:
            raw_ts = f"{row[date_pair_idx].strip()} {row[time_pair_idx].strip()}".strip()
        else:
            assert ts_idx is not None
            raw_ts = row[ts_idx].strip()

        try:
            dt = parse_timestamp(raw_ts)
        except ValueError as exc:
            raise ValueError(f"Row {row_number} in {source_label}: {exc}") from exc
        norm_ts = _format_utc_iso(dt)

        kind = row[kind_idx].strip()
        if not kind:
            raise ValueError(f"Empty signal/kind at row {row_number} in {source_label}.")

        price = _parse_price(row[price_idx], row_number, source_label)

        signal_id = row[id_idx].strip() or None if id_idx is not None else None
        symbol = row[symbol_idx].strip() or None if symbol_idx is not None else None

        confirm_ts: str | None = None
        if confirm_idx is not None:
            raw_confirm = row[confirm_idx].strip()
            if raw_confirm:
                try:
                    confirm_dt = parse_timestamp(raw_confirm)
                except ValueError as exc:
                    raise ValueError(
                        f"Row {row_number} confirm_ts in {source_label}: {exc}"
                    ) from exc
                confirm_ts = _format_utc_iso(confirm_dt)

        rows.append(
            CsvSignalRow(
                ts=norm_ts,
                kind=kind,
                price=price,
                row_number=row_number,
                signal_id=signal_id,
                confirm_ts=confirm_ts,
                symbol=symbol,
                raw_ts=raw_ts,
            )
        )

    return rows, file_sha, detected_platform


def _row_sort_key(row: CsvSignalRow) -> tuple[datetime, str, str, float, int]:
    return (
        parse_timestamp(row.ts),
        row.symbol or "",
        _normalize_kind(row.kind),
        row.price,
        row.row_number,
    )


def _match_by_symbol_ts(
    early_rows: list[CsvSignalRow],
    late_rows: list[CsvSignalRow],
    price_tol: float,
    defects: list[CsvAuditDefect],
) -> tuple[int, int, int, int]:
    """Match rows grouped by (symbol, ts).

    Returns (unchanged, disappeared, backfilled, mutated).
    """
    early_groups: dict[tuple[str, str], list[CsvSignalRow]] = defaultdict(list)
    late_groups: dict[tuple[str, str], list[CsvSignalRow]] = defaultdict(list)
    for row in early_rows:
        early_groups[(row.symbol or "", row.ts)].append(row)
    for row in late_rows:
        late_groups[(row.symbol or "", row.ts)].append(row)

    unchanged = 0
    disappeared = 0
    backfilled = 0
    mutated = 0

    all_keys = sorted(
        set(early_groups) | set(late_groups),
        key=lambda item: (parse_timestamp(item[1]), item[0]),
    )
    for sym, ts in all_keys:
        e_list = sorted(early_groups.get((sym, ts), []), key=_row_sort_key)
        l_list = sorted(late_groups.get((sym, ts), []), key=_row_sort_key)
        l_used = [False] * len(l_list)
        e_unmatched: list[CsvSignalRow] = []

        # Pass 1: exact (normalized kind, price within price_tol) pairs.
        for e_row in e_list:
            e_kind_norm = _normalize_kind(e_row.kind)
            matched_idx: int | None = None
            for idx, l_row in enumerate(l_list):
                if l_used[idx]:
                    continue
                if (
                    _normalize_kind(l_row.kind) == e_kind_norm
                    and math.isclose(e_row.price, l_row.price, rel_tol=0.0, abs_tol=price_tol)
                ):
                    matched_idx = idx
                    break
            if matched_idx is not None:
                l_used[matched_idx] = True
                unchanged += 1
            else:
                e_unmatched.append(e_row)

        l_unmatched = [l_row for idx, l_row in enumerate(l_list) if not l_used[idx]]

        # Pass 2: remaining pairs at same (symbol, ts) are mutated signals.
        pair_count = min(len(e_unmatched), len(l_unmatched))
        for i in range(pair_count):
            e_row = e_unmatched[i]
            l_row = l_unmatched[i]
            mutated += 1
            changes: list[str] = []
            if _normalize_kind(e_row.kind) != _normalize_kind(l_row.kind):
                changes.append(f"kind {e_row.kind!r} -> {l_row.kind!r}")
            if not math.isclose(e_row.price, l_row.price, rel_tol=0.0, abs_tol=price_tol):
                changes.append(f"price {e_row.price:.6f} -> {l_row.price:.6f}")
            defects.append(
                CsvAuditDefect(
                    defect_type="mutated_signal",
                    ts=ts,
                    signal_id=e_row.signal_id or l_row.signal_id,
                    symbol=sym or None,
                    early_kind=e_row.kind,
                    late_kind=l_row.kind,
                    early_price=e_row.price,
                    late_price=l_row.price,
                    details="Signal mutated at same timestamp: " + "; ".join(changes),
                )
            )

        for e_row in e_unmatched[pair_count:]:
            disappeared += 1
            defects.append(
                CsvAuditDefect(
                    defect_type="disappeared_signal",
                    ts=e_row.ts,
                    signal_id=e_row.signal_id,
                    symbol=e_row.symbol,
                    early_kind=e_row.kind,
                    late_kind=None,
                    early_price=e_row.price,
                    late_price=None,
                    details=f"Signal present in early snapshot disappeared in late snapshot ({e_row.kind} @ {e_row.price:.6f}).",
                )
            )

        for l_row in l_unmatched[pair_count:]:
            backfilled += 1
            defects.append(
                CsvAuditDefect(
                    defect_type="backfilled_signal",
                    ts=l_row.ts,
                    signal_id=l_row.signal_id,
                    symbol=l_row.symbol,
                    early_kind=None,
                    late_kind=l_row.kind,
                    early_price=None,
                    late_price=l_row.price,
                    details=f"Historical signal retroactively appeared inside cutoff window ({l_row.kind} @ {l_row.price:.6f}).",
                )
            )

    return unchanged, disappeared, backfilled, mutated


def audit_csv_rows(
    early_rows: list[CsvSignalRow],
    late_rows: list[CsvSignalRow],
    *,
    platform: str = "auto",
    cutoff_ts: str | None = None,
    price_tol: float = 1e-6,
    case_name: str = "csv_audit",
    early_file: str = "early.csv",
    late_file: str = "late.csv",
    early_csv_sha256: str = "",
    late_csv_sha256: str = "",
) -> CsvAuditSummary:
    """Deterministically diff two normalized lists of CsvSignalRow objects."""
    resolved_platform = _validate_platform(platform)
    if price_tol < 0 or not math.isfinite(price_tol):
        raise ValueError(f"price_tol must be a finite non-negative float, got {price_tol!r}.")

    cutoff_dt: datetime | None
    if cutoff_ts is not None:
        cutoff_dt = parse_timestamp(cutoff_ts)
    elif early_rows:
        cutoff_dt = max(parse_timestamp(r.ts) for r in early_rows)
    else:
        cutoff_dt = None

    cutoff_iso = _format_utc_iso(cutoff_dt) if cutoff_dt is not None else None

    if cutoff_dt is None:
        early_window: list[CsvSignalRow] = []
        late_window: list[CsvSignalRow] = []
        new_post_cutoff_signals = 0
    else:
        early_window = [r for r in early_rows if parse_timestamp(r.ts) <= cutoff_dt]
        late_window = [r for r in late_rows if parse_timestamp(r.ts) <= cutoff_dt]
        new_post_cutoff_signals = sum(1 for r in late_rows if parse_timestamp(r.ts) > cutoff_dt)

    defects: list[CsvAuditDefect] = []

    # Causal order check: confirm_ts < ts is impossible without look-ahead.
    causal_order_violations = 0
    seen_causal_keys: set[tuple[str, str, str, str, str, float]] = set()
    for row in [*early_window, *late_window]:
        if row.confirm_ts is None:
            continue
        if parse_timestamp(row.confirm_ts) < parse_timestamp(row.ts):
            dedup_key = (
                row.symbol or "",
                row.signal_id or "",
                row.ts,
                row.confirm_ts,
                _normalize_kind(row.kind),
                round(float(row.price), 6),
            )
            if dedup_key in seen_causal_keys:
                continue
            seen_causal_keys.add(dedup_key)
            causal_order_violations += 1
            defects.append(
                CsvAuditDefect(
                    defect_type="causal_order_violation",
                    ts=row.ts,
                    signal_id=row.signal_id,
                    symbol=row.symbol,
                    early_kind=row.kind,
                    late_kind=row.kind,
                    early_price=row.price,
                    late_price=row.price,
                    details=(
                        f"confirm_ts ({row.confirm_ts}) precedes signal timestamp ({row.ts})."
                    ),
                )
            )

    unchanged = 0
    disappeared = 0
    backfilled = 0
    shifted = 0
    mutated = 0

    use_signal_id = any(r.signal_id for r in early_window) or any(r.signal_id for r in late_window)
    if use_signal_id:
        early_with_id = [r for r in early_window if r.signal_id]
        late_with_id = [r for r in late_window if r.signal_id]
        early_without_id = [r for r in early_window if not r.signal_id]
        late_without_id = [r for r in late_window if not r.signal_id]

        e_by_id: dict[tuple[str, str], list[CsvSignalRow]] = defaultdict(list)
        l_by_id: dict[tuple[str, str], list[CsvSignalRow]] = defaultdict(list)
        for row in early_with_id:
            e_by_id[(row.symbol or "", row.signal_id or "")].append(row)
        for row in late_with_id:
            l_by_id[(row.symbol or "", row.signal_id or "")].append(row)

        for key in sorted(set(e_by_id) | set(l_by_id)):
            sym, sig_id = key
            e_list = sorted(e_by_id.get(key, []), key=_row_sort_key)
            l_list = sorted(l_by_id.get(key, []), key=_row_sort_key)
            pair_count = min(len(e_list), len(l_list))
            for i in range(pair_count):
                e_row = e_list[i]
                l_row = l_list[i]
                same_ts = parse_timestamp(e_row.ts) == parse_timestamp(l_row.ts)
                same_kind = _normalize_kind(e_row.kind) == _normalize_kind(l_row.kind)
                same_price = math.isclose(e_row.price, l_row.price, rel_tol=0.0, abs_tol=price_tol)
                if same_ts and same_kind and same_price:
                    unchanged += 1
                elif not same_ts:
                    shifted += 1
                    notes = [f"ts {e_row.ts} -> {l_row.ts}"]
                    if not same_kind:
                        notes.append(f"kind {e_row.kind!r} -> {l_row.kind!r}")
                    if not same_price:
                        notes.append(f"price {e_row.price:.6f} -> {l_row.price:.6f}")
                    defects.append(
                        CsvAuditDefect(
                            defect_type="timestamp_shift",
                            ts=e_row.ts,
                            signal_id=sig_id,
                            symbol=sym or None,
                            early_kind=e_row.kind,
                            late_kind=l_row.kind,
                            early_price=e_row.price,
                            late_price=l_row.price,
                            details="Signal shifted across timestamps: " + "; ".join(notes),
                        )
                    )
                else:
                    mutated += 1
                    notes = []
                    if not same_kind:
                        notes.append(f"kind {e_row.kind!r} -> {l_row.kind!r}")
                    if not same_price:
                        notes.append(f"price {e_row.price:.6f} -> {l_row.price:.6f}")
                    defects.append(
                        CsvAuditDefect(
                            defect_type="mutated_signal",
                            ts=e_row.ts,
                            signal_id=sig_id,
                            symbol=sym or None,
                            early_kind=e_row.kind,
                            late_kind=l_row.kind,
                            early_price=e_row.price,
                            late_price=l_row.price,
                            details="Signal mutated at same timestamp: " + "; ".join(notes),
                        )
                    )
            for e_row in e_list[pair_count:]:
                disappeared += 1
                defects.append(
                    CsvAuditDefect(
                        defect_type="disappeared_signal",
                        ts=e_row.ts,
                        signal_id=sig_id,
                        symbol=sym or None,
                        early_kind=e_row.kind,
                        late_kind=None,
                        early_price=e_row.price,
                        late_price=None,
                        details=f"Signal {sig_id!r} present in early snapshot disappeared in late snapshot.",
                    )
                )
            for l_row in l_list[pair_count:]:
                backfilled += 1
                defects.append(
                    CsvAuditDefect(
                        defect_type="backfilled_signal",
                        ts=l_row.ts,
                        signal_id=sig_id,
                        symbol=sym or None,
                        early_kind=None,
                        late_kind=l_row.kind,
                        early_price=None,
                        late_price=l_row.price,
                        details=f"Signal {sig_id!r} retroactively appeared inside cutoff window.",
                    )
                )

        if early_without_id or late_without_id:
            u2, d2, b2, m2 = _match_by_symbol_ts(
                early_without_id, late_without_id, price_tol, defects
            )
            unchanged += u2
            disappeared += d2
            backfilled += b2
            mutated += m2
    else:
        unchanged, disappeared, backfilled, mutated = _match_by_symbol_ts(
            early_window, late_window, price_tol, defects
        )

    defects.sort(
        key=lambda d: (
            parse_timestamp(d.ts),
            d.defect_type,
            d.symbol or "",
            d.signal_id or "",
            d.early_kind or "",
            d.late_kind or "",
        )
    )

    total_early = len(early_window)
    total_late = len(late_window)
    disappeared_rate = disappeared / total_early if total_early > 0 else 0.0
    shift_rate = shifted / total_early if total_early > 0 else 0.0
    mutation_rate = mutated / total_early if total_early > 0 else 0.0
    backfill_rate = backfilled / total_late if total_late > 0 else 0.0

    defect_total = disappeared + backfilled + shifted + mutated + causal_order_violations
    if total_early == 0 and total_late == 0:
        overall_repaint_rate = 0.0
    else:
        event_denom = max(total_early + backfilled, total_late, 1)
        overall_repaint_rate = min(1.0, defect_total / event_denom)

    if total_early == 0:
        status = "EMPTY_WINDOW"
        passed = False
    elif defect_total == 0:
        status = "PASS"
        passed = True
    else:
        status = "REPAINT_DETECTED"
        passed = False

    return CsvAuditSummary(
        case_name=case_name,
        platform=resolved_platform,
        early_file=early_file,
        late_file=late_file,
        early_csv_sha256=early_csv_sha256,
        late_csv_sha256=late_csv_sha256,
        cutoff_ts=cutoff_iso,
        price_tol=price_tol,
        total_early_in_window=total_early,
        total_late_in_window=total_late,
        unchanged_signals=unchanged,
        disappeared_signals=disappeared,
        backfilled_signals=backfilled,
        shifted_signals=shifted,
        mutated_signals=mutated,
        causal_order_violations=causal_order_violations,
        new_post_cutoff_signals=new_post_cutoff_signals,
        disappeared_rate=disappeared_rate,
        backfill_rate=backfill_rate,
        shift_rate=shift_rate,
        mutation_rate=mutation_rate,
        overall_repaint_rate=overall_repaint_rate,
        status=status,
        passed=passed,
        defects=defects,
    )


def audit_csv_snapshots(
    early_path: Path | str,
    late_path: Path | str,
    *,
    platform: str = "auto",
    cutoff_ts: str | None = None,
    price_tol: float = 1e-6,
    ts_col: str | None = None,
    kind_col: str | None = None,
    price_col: str | None = None,
    id_col: str | None = None,
    confirm_ts_col: str | None = None,
    case_name: str | None = None,
) -> CsvAuditSummary:
    """Load and audit an early/late pair of exported CSV signal snapshots."""
    early_p = Path(early_path)
    late_p = Path(late_path)

    early_rows, early_sha, early_platform = load_csv_signals(
        early_p,
        platform=platform,
        ts_col=ts_col,
        kind_col=kind_col,
        price_col=price_col,
        id_col=id_col,
        confirm_ts_col=confirm_ts_col,
    )
    late_rows, late_sha, late_platform = load_csv_signals(
        late_p,
        platform=platform,
        ts_col=ts_col,
        kind_col=kind_col,
        price_col=price_col,
        id_col=id_col,
        confirm_ts_col=confirm_ts_col,
    )

    resolved_platform = platform if platform != "auto" else (
        early_platform if early_platform != "auto" else late_platform
    )
    resolved_case = case_name if case_name is not None else f"{early_p.stem}_vs_{late_p.stem}"

    return audit_csv_rows(
        early_rows,
        late_rows,
        platform=resolved_platform,
        cutoff_ts=cutoff_ts,
        price_tol=price_tol,
        case_name=resolved_case,
        early_file=early_p.name,
        late_file=late_p.name,
        early_csv_sha256=early_sha,
        late_csv_sha256=late_sha,
    )


def _fmt_pct(rate: float) -> str:
    return f"{rate * 100.0:.2f}%"


def build_csv_audit_scorecard(
    summaries: list[CsvAuditSummary],
    *,
    mode: str = "standard",
) -> dict[str, Any]:
    """Build a canonical JSON-ready scorecard for CSV snapshot audits."""
    unsigned: dict[str, Any] = {
        "schema": CSV_AUDIT_SCORECARD_SCHEMA,
        "mode": mode,
        "governance": {
            "LIVE_TRADING_APPROVED": "NO",
            "real_capital_trades": 0,
            "synthetic_samples_only": mode == "demo",
            "third_party_scores_fabricated": False,
        },
        "summary_count": len(summaries),
        "summaries": [item.to_dict() for item in summaries],
    }
    digest = sha256_hex(canonical_json_bytes(unsigned))
    return {
        **unsigned,
        "scorecard_sha256": digest,
    }


def build_csv_audit_manifest(
    scorecard: dict[str, Any],
    *,
    salt_hex: str | None = None,
    mode: str = "standard",
) -> dict[str, Any]:
    """Build a CHANPROOF_BLIND_COMMIT_V1 manifest for a CSV audit scorecard."""
    compact_payload: dict[str, Any] = {
        "schema": scorecard["schema"],
        "mode": scorecard["mode"],
        "governance": scorecard["governance"],
        "scorecard_sha256": scorecard["scorecard_sha256"],
        "case_metrics": [
            {
                "case_name": item["case_name"],
                "platform": item["platform"],
                "early_csv_sha256": item["early_csv_sha256"],
                "late_csv_sha256": item["late_csv_sha256"],
                "cutoff_ts": item["cutoff_ts"],
                "total_early_in_window": item["total_early_in_window"],
                "total_late_in_window": item["total_late_in_window"],
                "unchanged_signals": item["unchanged_signals"],
                "disappeared_signals": item["disappeared_signals"],
                "backfilled_signals": item["backfilled_signals"],
                "shifted_signals": item["shifted_signals"],
                "mutated_signals": item["mutated_signals"],
                "causal_order_violations": item["causal_order_violations"],
                "new_post_cutoff_signals": item["new_post_cutoff_signals"],
                "overall_repaint_rate": item["overall_repaint_rate"],
                "status": item["status"],
                "passed": item["passed"],
            }
            for item in scorecard["summaries"]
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


def render_csv_audit_markdown(scorecard: dict[str, Any], manifest: dict[str, Any]) -> str:
    """Render a transparent Markdown audit report for CSV snapshot comparisons."""
    lines: list[str] = [
        "# chanlun-bench CSV Anti-Repaint Audit Report",
        "",
        "> Governance status: `LIVE_TRADING_APPROVED = NO` · `real_capital_trades = 0`.",
        "",
        f"- **Scorecard Schema**: `{scorecard['schema']}`",
        f"- **Scorecard SHA-256**: `{scorecard['scorecard_sha256']}`",
        f"- **Blind Commit (`CHANPROOF_BLIND_COMMIT_V1`)**: `{manifest['commitment']['commitment_sha256']}`",
        f"- **Run Mode**: `{scorecard['mode']}`",
        "",
        "## Summary",
        "",
        "| Case | Platform | Status | Early/Late (Window) | Unchanged | Disappeared | Backfilled | Shifted | Mutated | Causal Violations | Post-Cutoff | Overall Repaint |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in scorecard["summaries"]:
        lines.append(
            "| `{name}` | `{plat}` | `{status}` | {e}/{l} | {u} | {d} | {b} | {s} | {m} | {c} | {post} | {rate} |".format(
                name=item["case_name"],
                plat=item["platform"],
                status=item["status"],
                e=item["total_early_in_window"],
                l=item["total_late_in_window"],
                u=item["unchanged_signals"],
                d=item["disappeared_signals"],
                b=item["backfilled_signals"],
                s=item["shifted_signals"],
                m=item["mutated_signals"],
                c=item["causal_order_violations"],
                post=item["new_post_cutoff_signals"],
                rate=_fmt_pct(item["overall_repaint_rate"]),
            )
        )

    lines.extend(["", "## Detected Defects", ""])
    for item in scorecard["summaries"]:
        lines.append(f"### `{item['case_name']}` (`{item['status']}`)")
        lines.append("")
        lines.append(f"- Early CSV: `{item['early_file']}` (`{item['early_csv_sha256']}`)")
        lines.append(f"- Late CSV: `{item['late_file']}` (`{item['late_csv_sha256']}`)")
        lines.append(f"- Cutoff Timestamp: `{item['cutoff_ts']}`")
        lines.append("")
        if not item["defects"]:
            lines.append("No defects detected inside the cutoff window.")
            lines.append("")
            continue
        lines.append("| Defect Type | Timestamp | Signal ID | Symbol | Details |")
        lines.append("| --- | --- | --- | --- | --- |")
        for d in item["defects"]:
            lines.append(
                f"| `{d['defect_type']}` | `{d['ts']}` | `{d['signal_id'] or '-'}` | "
                f"`{d['symbol'] or '-'}` | {d['details']} |"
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


def write_csv_audit_bundle(
    output_dir: Path | str,
    summaries: list[CsvAuditSummary],
    *,
    mode: str = "standard",
    salt_hex: str | None = None,
) -> dict[str, Path]:
    """Write csv_audit_report.md, csv_audit_scorecard.json, and blind_commit_manifest.json."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scorecard = build_csv_audit_scorecard(summaries, mode=mode)
    manifest = build_csv_audit_manifest(scorecard, salt_hex=salt_hex, mode=mode)
    markdown = render_csv_audit_markdown(scorecard, manifest)

    report_path = out_dir / "csv_audit_report.md"
    scorecard_path = out_dir / "csv_audit_scorecard.json"
    manifest_path = out_dir / "blind_commit_manifest.json"

    report_path.write_text(markdown, encoding="utf-8")
    scorecard_path.write_text(
        json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return {
        "report": report_path,
        "scorecard": scorecard_path,
        "manifest": manifest_path,
    }
