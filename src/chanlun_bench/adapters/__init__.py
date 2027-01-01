# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Adapter registry for built-in baselines and optional third-party engines."""

from __future__ import annotations

import importlib.util

from chanlun_bench.adapters.base import AdapterUnavailableError, ChanEngineAdapter
from chanlun_bench.adapters.chanpy_adapter import ChanPyAdapter
from chanlun_bench.adapters.czsc_adapter import CzscAdapter
from chanlun_bench.adapters.reference_baselines import (
    NaiveGlobalSwingBaseline,
    StrictCausalFractalBaseline,
)

ADAPTER_CATALOG: dict[str, dict[str, str]] = {
    "strict_causal_fractal": {
        "role": "built_in_causal_baseline",
        "package": "chanlun-bench (built-in)",
        "install_cmd": "Built in",
        "run_cmd": "chanlun-bench run --adapter strict_causal_fractal --output artifacts/strict_report",
    },
    "naive_global_swing": {
        "role": "built_in_negative_baseline",
        "package": "chanlun-bench (built-in)",
        "install_cmd": "Built in",
        "run_cmd": "chanlun-bench run --adapter naive_global_swing --output artifacts/naive_report",
    },
    "czsc": {
        "role": "optional_third_party_adapter",
        "package": "czsc (waditu/czsc)",
        "install_cmd": "pip install czsc",
        "run_cmd": "chanlun-bench run --adapter czsc --output artifacts/czsc_report",
    },
    "chanpy": {
        "role": "optional_third_party_adapter",
        "package": "chan.py (Vespa314/chan.py)",
        "install_cmd": "pip install git+https://github.com/Vespa314/chan.py.git",
        "run_cmd": "chanlun-bench run --adapter chanpy --output artifacts/chanpy_report",
    },
}


def is_adapter_available(name: str) -> bool:
    """Return True if the adapter is built-in or its optional dependency is importable."""
    key = name.strip().lower()
    if key in {"strict_causal_fractal", "naive_global_swing"}:
        return True
    if key == "czsc":
        return importlib.util.find_spec("czsc") is not None
    if key == "chanpy":
        return importlib.util.find_spec("Chan") is not None
    return False


def get_adapter(name: str) -> ChanEngineAdapter:
    """Instantiate an adapter by canonical name."""
    key = name.strip().lower()
    if key == "strict_causal_fractal":
        return StrictCausalFractalBaseline()
    if key == "naive_global_swing":
        return NaiveGlobalSwingBaseline()
    if key == "czsc":
        return CzscAdapter()
    if key == "chanpy":
        return ChanPyAdapter()
    supported = ", ".join(sorted(ADAPTER_CATALOG.keys()))
    raise ValueError(f"Unknown adapter {name!r}. Supported adapters: {supported}")


def list_adapters() -> list[dict[str, object]]:
    """Return structured metadata and local availability for every registered adapter."""
    rows: list[dict[str, object]] = []
    for name in sorted(ADAPTER_CATALOG.keys()):
        meta = ADAPTER_CATALOG[name]
        rows.append(
            {
                "name": name,
                "available": is_adapter_available(name),
                **meta,
            }
        )
    return rows


__all__ = [
    "ADAPTER_CATALOG",
    "AdapterUnavailableError",
    "ChanEngineAdapter",
    "ChanPyAdapter",
    "CzscAdapter",
    "NaiveGlobalSwingBaseline",
    "StrictCausalFractalBaseline",
    "get_adapter",
    "is_adapter_available",
    "list_adapters",
]
