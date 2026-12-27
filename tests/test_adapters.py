"""Tests for adapter registry and clean ImportError handling."""

from __future__ import annotations

import builtins
from typing import Any

import pytest

from chanlun_bench.adapters import (
    AdapterUnavailableError,
    ChanPyAdapter,
    CzscAdapter,
    get_adapter,
    list_adapters,
)


def _block_import(monkeypatch: pytest.MonkeyPatch, blocked_prefixes: set[str]) -> None:
    real_import = builtins.__import__

    def guarded_import(name: str, *args: Any, **kwargs: Any) -> Any:
        root = name.split(".")[0]
        if root in blocked_prefixes:
            raise ImportError(f"Blocked optional import: {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)


def test_list_adapters_contains_builtins_and_optional() -> None:
    rows = list_adapters()
    names = {row["name"] for row in rows}
    assert names == {"strict_causal_fractal", "naive_global_swing", "czsc", "chanpy"}
    by_name = {row["name"]: row for row in rows}
    assert by_name["strict_causal_fractal"]["available"] is True
    assert by_name["naive_global_swing"]["available"] is True


def test_unknown_adapter_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown adapter"):
        get_adapter("nonexistent_engine")


def test_czsc_adapter_raises_clean_import_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _block_import(monkeypatch, {"czsc"})
    with pytest.raises(AdapterUnavailableError, match="pip install czsc") as exc_info:
        CzscAdapter()
    assert isinstance(exc_info.value, ImportError)


def test_chanpy_adapter_raises_clean_import_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _block_import(monkeypatch, {"Chan", "Common", "KLine"})
    with pytest.raises(AdapterUnavailableError, match="Vespa314/chan.py") as exc_info:
        ChanPyAdapter()
    assert isinstance(exc_info.value, ImportError)
