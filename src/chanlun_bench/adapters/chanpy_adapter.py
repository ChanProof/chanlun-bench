# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Optional adapter for `chan.py` (`Vespa314/chan.py`).

This module contains zero hardcoded or fabricated benchmark scores. When `chan.py`
is not installed, instantiation raises `AdapterUnavailableError` (an `ImportError`
subclass) with exact local install and reproduction instructions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from chanlun_bench.adapters.base import AdapterUnavailableError
from chanlun_bench.models import Bar, Signal

CHANPY_INSTALL_HINT = (
    "Optional dependency 'chan.py' (Vespa314/chan.py) is not installed.\n"
    "To benchmark chan.py locally on the exact same synthetic suite:\n"
    "  pip install git+https://github.com/Vespa314/chan.py.git\n"
    "  chanlun-bench run --adapter chanpy --output artifacts/chanpy_report"
)


class ChanPyAdapter:
    """Adapter wrapping `Vespa314/chan.py` stroke output for causal replay testing."""

    name = "chanpy"
    role = "optional_third_party_adapter"
    description = (
        "Optional adapter for Vespa314/chan.py (morphology & multi-timeframe framework). "
        "Measures BI endpoint stability under bars[:k+1] replay."
    )

    def __init__(self) -> None:
        try:
            import Chan  # type: ignore[import-not-found]
            from Common.CEnum import DATA_FIELD, KL_TYPE  # type: ignore[import-not-found]
            from Common.CTime import CTime  # type: ignore[import-not-found]
            from KLine.KLine_Unit import CKLine_Unit  # type: ignore[import-not-found]
        except ImportError as exc:
            raise AdapterUnavailableError(CHANPY_INSTALL_HINT) from exc

        self._chan_mod: Any = Chan
        self._data_field: Any = DATA_FIELD
        self._kl_type: Any = KL_TYPE
        self._ctime: Any = CTime
        self._kline_unit: Any = CKLine_Unit
        self.version = str(getattr(Chan, "__version__", "unknown"))

    def run(self, bars: list[Bar]) -> list[Signal]:
        if not bars:
            return []

        df = self._data_field
        kl_units = []
        ts_to_idx: dict[str, int] = {}
        for bar in bars:
            dt = datetime.strptime(bar.ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            ts_key = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            ts_to_idx[ts_key] = bar.index
            item = {
                df.FIELD_TIME: self._ctime(dt.year, dt.month, dt.day, dt.hour, dt.minute),
                df.FIELD_OPEN: bar.open,
                df.FIELD_HIGH: bar.high,
                df.FIELD_LOW: bar.low,
                df.FIELD_CLOSE: bar.close,
                df.FIELD_VOLUME: bar.volume,
            }
            kl_units.append(self._kline_unit(item))

        chan_obj = self._chan_mod.CChan(
            code="SYNTH.CLB",
            kl_type_list=[self._kl_type.K_30M],
        )
        chan_obj.trigger_load({self._kl_type.K_30M: kl_units})
        kl_data = chan_obj[0]

        cutoff_k = len(bars) - 1
        signals: list[Signal] = []
        for bi_idx, bi in enumerate(getattr(kl_data, "bi_list", [])):
            end_val = bi.get_end_val()
            end_klu = bi.get_end_klu()
            end_time = end_klu.time
            ts_key = (
                f"{end_time.year:04d}-{end_time.month:02d}-{end_time.day:02d}"
                f"T{end_time.hour:02d}:{end_time.minute:02d}:00Z"
            )
            bar_idx = ts_to_idx.get(ts_key, cutoff_k)
            kind = "STROKE_HIGH" if bi.is_up() else "STROKE_LOW"
            signals.append(
                Signal(
                    signal_id=f"{kind}:{bar_idx}",
                    kind=kind,
                    bar_index=bar_idx,
                    birth_k=cutoff_k,
                    price=float(end_val),
                    ts=bars[bar_idx].ts,
                    meta={"bi_index": bi_idx},
                )
            )
        return signals
