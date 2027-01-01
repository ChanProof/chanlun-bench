# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""chanlun-bench: Causal replay look-ahead bias benchmark for ChanLun engines."""

from chanlun_bench.canonical import (
    BLIND_COMMIT_DOMAIN,
    canonical_json_dumps,
    compute_blind_commit,
    sha256_hex,
    verify_blind_commit,
)
from chanlun_bench.causal_harness import evaluate_adapter, evaluate_fixture
from chanlun_bench.dataset_generator import (
    DATASET_SCHEMA_VERSION,
    build_canon_edge_cases,
    load_dataset,
    write_dataset,
)
from chanlun_bench.models import (
    AdapterSummary,
    Bar,
    CaseResult,
    EdgeCaseFixture,
    Signal,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BLIND_COMMIT_DOMAIN",
    "DATASET_SCHEMA_VERSION",
    "AdapterSummary",
    "Bar",
    "CaseResult",
    "EdgeCaseFixture",
    "Signal",
    "build_canon_edge_cases",
    "canonical_json_dumps",
    "compute_blind_commit",
    "evaluate_adapter",
    "evaluate_fixture",
    "load_dataset",
    "sha256_hex",
    "verify_blind_commit",
    "write_dataset",
]
