# Copyright (c) 2026 ChanProof Open Source Contributors
# SPDX-License-Identifier: MIT
# Source: https://github.com/ChanProof/chanlun-bench
"""Module entry point for `python -m chanlun_bench`."""

import sys

from chanlun_bench.cli import main

if __name__ == "__main__":
    sys.exit(main())
