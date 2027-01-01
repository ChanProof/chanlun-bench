# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Adapter protocol and exception hierarchy for chanlun-bench."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from chanlun_bench.models import Bar, Signal


class AdapterUnavailableError(ImportError):
    """Raised when an optional third-party ChanLun engine dependency is not installed."""


@runtime_checkable
class ChanEngineAdapter(Protocol):
    """Uniform protocol implemented by all built-in and optional engine adapters."""

    name: str
    version: str
    role: str
    description: str

    def run(self, bars: list[Bar]) -> list[Signal]:
        """Process an ordered prefix or full bar stream and emit normalized signals."""
        raise NotImplementedError
