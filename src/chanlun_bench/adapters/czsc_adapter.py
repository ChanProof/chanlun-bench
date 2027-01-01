# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Optional adapter for `czsc` (`waditu/czsc`).

This module contains zero hardcoded or fabricated benchmark scores. When `czsc`
is not installed, instantiation raises `AdapterUnavailableError` (an `ImportError`
subclass) with exact local install and reproduction instructions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from chanlun_bench.adapters.base import AdapterUnavailableError
from chanlun_bench.models import Bar, Signal

CZSC_INSTALL_HINT = (
    "Optional dependency 'czsc' (waditu/czsc) is not installed.\n"
    "To benchmark czsc locally on the exact same synthetic suite:\n"
    "  pip install czsc\n"
    "  chanlun-bench run --adapter czsc --output artifacts/czsc_report"
)


class CzscAdapter:
    """Adapter wrapping `waditu/czsc` stroke (BI) output for causal replay testing."""

    name = "czsc"
    role = "optional_third_party_adapter"
    description = (
        "Optional adapter for waditu/czsc (Rust-accelerated backtest & Tushare ecosystem). "
        "Measures confirmed BI endpoints under bars[:k+1] replay."
    )

    def __init__(self, symbol: str = "SYNTH.CLB") -> None:
        self.symbol = symbol
        try:
            import czsc  # type: ignore[import-not-found]
        except ImportError as exc:
            raise AdapterUnavailableError(CZSC_INSTALL_HINT) from exc

        self._czsc: Any = czsc
        self.version = str(getattr(czsc, "__version__", "unknown"))

    def run(self, bars: list[Bar]) -> list[Signal]:
        if not bars:
            return []

        raw_bar_cls = self._czsc.RawBar
        freq_enum = self._czsc.Freq
        czsc_cls = self._czsc.CZSC

        freq = getattr(freq_enum, "F30", None) or getattr(freq_enum, "D")
        ts_to_idx: dict[str, int] = {}
        raw_bars = []
        for bar in bars:
            dt = datetime.strptime(bar.ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            ts_key = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            ts_to_idx[ts_key] = bar.index
            raw_bars.append(
                raw_bar_cls(
                    symbol=self.symbol,
                    id=bar.index,
                    dt=dt,
                    freq=freq,
                    open=bar.open,
                    close=bar.close,
                    high=bar.high,
                    low=bar.low,
                    vol=bar.volume,
                    amount=bar.volume * bar.close,
                )
            )

        engine = czsc_cls(raw_bars)
        cutoff_k = len(bars) - 1
        signals: list[Signal] = []
        for bi_idx, bi in enumerate(getattr(engine, "bi_list", [])):
            fx_b = getattr(bi, "fx_b", None)
            if fx_b is None:
                continue
            dt_val = getattr(fx_b, "dt", None)
            if dt_val is None:
                continue
            if getattr(dt_val, "tzinfo", None) is None:
                dt_val = dt_val.replace(tzinfo=timezone.utc)
            ts_key = dt_val.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            bar_idx = ts_to_idx.get(ts_key, cutoff_k)
            direction_text = str(getattr(bi, "direction", "")).lower()
            kind = "STROKE_HIGH" if "up" in direction_text or "向上" in direction_text else "STROKE_LOW"
            price = float(getattr(fx_b, "fx", bars[bar_idx].close))
            signals.append(
                Signal(
                    signal_id=f"{kind}:{bar_idx}",
                    kind=kind,
                    bar_index=bar_idx,
                    birth_k=cutoff_k,
                    price=price,
                    ts=bars[bar_idx].ts,
                    meta={"bi_index": bi_idx},
                )
            )
        return signals
