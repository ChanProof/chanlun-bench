"""End-to-end CLI tests for chanlun-bench."""

from __future__ import annotations

import builtins
import json
from pathlib import Path
from typing import Any

import pytest

from chanlun_bench.canonical import verify_blind_commit
from chanlun_bench.cli import main


def test_cli_list_adapters(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["list-adapters"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "strict_causal_fractal" in out
    assert "naive_global_swing" in out
    assert "czsc" in out
    assert "chanpy" in out


def test_cli_generate_dataset(tmp_path: Path) -> None:
    out_file = tmp_path / "canon.json"
    rc = main(["generate-dataset", "--output", str(out_file)])
    assert rc == 0
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["fixture_count"] == 40
    assert len(payload["dataset_sha256"]) == 64


def test_cli_run_demo_is_deterministic_and_verifiable(tmp_path: Path) -> None:
    out1 = tmp_path / "demo1"
    out2 = tmp_path / "demo2"

    assert main(["run", "--demo", "--output", str(out1)]) == 0
    assert main(["run", "--demo", "--output", str(out2)]) == 0

    assert (out1 / "scorecard.json").read_bytes() == (out2 / "scorecard.json").read_bytes()
    assert (out1 / "blind_commit_manifest.json").read_bytes() == (
        out2 / "blind_commit_manifest.json"
    ).read_bytes()
    assert (out1 / "leaderboard.md").read_bytes() == (out2 / "leaderboard.md").read_bytes()

    manifest = json.loads((out1 / "blind_commit_manifest.json").read_text(encoding="utf-8"))
    assert verify_blind_commit(
        manifest["payload"],
        manifest["commitment"]["salt_hex"],
        manifest["commitment"]["commitment_sha256"],
    )


def test_cli_run_single_builtin_adapter(tmp_path: Path) -> None:
    out_dir = tmp_path / "single"
    salt = "cd" * 32
    rc = main(
        [
            "run",
            "--adapter",
            "strict_causal_fractal",
            "--output",
            str(out_dir),
            "--salt-hex",
            salt,
        ]
    )
    assert rc == 0
    scorecard = json.loads((out_dir / "scorecard.json").read_text(encoding="utf-8"))
    assert len(scorecard["adapters"]) == 1
    assert scorecard["adapters"][0]["retroactive_repaint_rate"] == 0.0
    manifest = json.loads((out_dir / "blind_commit_manifest.json").read_text(encoding="utf-8"))
    assert manifest["commitment"]["salt_hex"] == salt
    assert manifest["non_production_demo_salt"] is False


def test_cli_rejects_unknown_adapter_and_bad_salt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc1 = main(["run", "--adapter", "does_not_exist", "--output", str(tmp_path / "x")])
    assert rc1 == 2
    assert "Unknown adapter" in capsys.readouterr().err

    rc2 = main(["run", "--demo", "--salt-hex", "bad", "--output", str(tmp_path / "y")])
    assert rc2 == 2
    assert "64 hex chars" in capsys.readouterr().err


def test_cli_optional_adapter_missing_returns_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real_import = builtins.__import__

    def guarded(name: str, *args: Any, **kwargs: Any) -> Any:
        if name.split(".")[0] == "czsc":
            raise ImportError("missing czsc")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    rc = main(["run", "--adapter", "czsc", "--output", str(tmp_path / "z")])
    assert rc == 2
    assert "pip install czsc" in capsys.readouterr().err
