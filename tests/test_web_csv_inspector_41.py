"""Cross-language (Python vs Browser JS) parity and offline hygiene tests for WO41."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from chanlun_bench.canonical import canonical_json_dumps, sha256_hex
from chanlun_bench.csv_audit import audit_csv_snapshots, load_demo_csv_sample_specs

_REPO_ROOT = Path(__file__).resolve().parent.parent
_WEB_DIR = _REPO_ROOT / "docs" / "web"
_HTML_PATH = _WEB_DIR / "csv-inspector.html"
_CORE_PATH = _WEB_DIR / "csv_audit_core.mjs"

_PARITY_FIELDS = (
    "platform",
    "cutoff_ts",
    "total_early_in_window",
    "total_late_in_window",
    "unchanged_signals",
    "disappeared_signals",
    "backfilled_signals",
    "shifted_signals",
    "mutated_signals",
    "causal_order_violations",
    "new_post_cutoff_signals",
    "disappeared_rate",
    "backfill_rate",
    "shift_rate",
    "mutation_rate",
    "overall_repaint_rate",
    "status",
    "passed",
    "early_csv_sha256",
    "late_csv_sha256",
    "defects",
)


def _require_node() -> str:
    node = shutil.which("node")
    if not node:
        pytest.fail("Node.js is required to execute WO41 Python-vs-JS parity tests.")
    return node


def _run_node_json(script: str) -> Any:
    node = _require_node()
    proc = subprocess.run(
        [node, "--input-type=module", "-e", script],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout)


def _extract_core_block(text: str, label: str) -> str:
    begin = "/* CSV_AUDIT_CORE_BEGIN */"
    end = "/* CSV_AUDIT_CORE_END */"
    assert begin in text and end in text, f"Missing core markers in {label}"
    start = text.index(begin)
    stop = text.index(end) + len(end)
    return text[start:stop]


def test_web_inspector_zero_external_cdn_and_strict_offline_csp() -> None:
    assert _HTML_PATH.is_file(), "Missing docs/web/csv-inspector.html"
    assert _CORE_PATH.is_file(), "Missing docs/web/csv_audit_core.mjs"

    html = _HTML_PATH.read_text(encoding="utf-8")
    core = _CORE_PATH.read_text(encoding="utf-8")

    # Byte-for-byte parity between standalone JS module and inlined HTML script block.
    assert _extract_core_block(html, "csv-inspector.html") == _extract_core_block(
        core, "csv_audit_core.mjs"
    )

    # Strict offline CSP meta tag.
    assert "http-equiv=\"Content-Security-Policy\"" in html
    assert "default-src 'none'" in html
    assert "connect-src 'none'" in html
    assert "font-src 'none'" in html

    # No external CDN loads or outbound networking calls.
    forbidden_network = [
        re.compile(r"<script[^>]+src=", re.IGNORECASE),
        re.compile(r"<link[^>]+href=", re.IGNORECASE),
        re.compile(r"<img[^>]+src=", re.IGNORECASE),
        re.compile(r"@import\b", re.IGNORECASE),
        re.compile(r"url\(\s*['\"]?(?:https?:|//)", re.IGNORECASE),
        re.compile(r"\bfetch\s*\("),
        re.compile(r"\bXMLHttpRequest\b"),
        re.compile(r"\bWebSocket\b"),
        re.compile(r"\bEventSource\b"),
        re.compile(r"\bsendBeacon\b"),
        re.compile(r"fonts\.googleapis\.com", re.IGNORECASE),
        re.compile(r"cdn\.jsdelivr\.net", re.IGNORECASE),
        re.compile(r"unpkg\.com", re.IGNORECASE),
        re.compile(r"cdnjs\.cloudflare\.com", re.IGNORECASE),
    ]
    for pattern in forbidden_network:
        assert not pattern.search(html), f"Forbidden external/network pattern {pattern.pattern!r} in HTML"
        assert not pattern.search(core), f"Forbidden external/network pattern {pattern.pattern!r} in core"

    # Required browser APIs for pure local operation.
    for api in ("new FileReader()", "new TextDecoder(", "gb18030", "crypto.subtle.digest"):
        assert api in html, f"Expected local API {api!r} in HTML"


def test_web_inspector_inline_script_syntax_valid(tmp_path: Path) -> None:
    html = _HTML_PATH.read_text(encoding="utf-8")
    m = re.search(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    assert m is not None, "Missing inline <script> block"
    js_file = tmp_path / "inline_check.js"
    js_file.write_text(m.group(1), encoding="utf-8")

    node = _require_node()
    proc = subprocess.run([node, "--check", str(js_file)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Inline JS syntax error:\n{proc.stderr}"


def test_web_inspector_bilingual_copy_governance_and_hygiene() -> None:
    html = _HTML_PATH.read_text(encoding="utf-8")
    core = _CORE_PATH.read_text(encoding="utf-8")

    required_tokens = [
        "100% 本地浏览器离线运算",
        "零字节上传",
        "100% Local Offline Computation",
        "Zero Bytes Uploaded",
        "LIVE_TRADING_APPROVED = NO",
        "real_capital_trades = 0",
        "非投资建议",
        "Not financial advice",
        "ChanProof",
        "pip install chanlun-bench",
        "chanlun-108-canon-notes",
        "https://chanproof.com/learn",
        "PASS",
        "REPAINT DETECTED",
        "EMPTY WINDOW",
        "tdx_zig_repaint_demo",
        "tradingview_pine_lookahead_demo",
        "python_causal_clean_demo",
    ]
    for token in required_tokens:
        assert token in html, f"Missing required token {token!r} in HTML"

    banned_regexes = [
        re.compile("-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        re.compile("(?:sk-|ghp_|gho_|AKIA)[A-Za-z0-9_-]{8,}"),
        re.compile(r"[A-Za-z]:\\\\"),
        re.compile(r"[A-Za-z]:\\Users\\"),
        re.compile(r"/Users/[A-Za-z0-9._-]+/"),
        re.compile("ChanProof-" + "Clean-Core-V2"),
        re.compile(r"\braw_" + r"1m\b"),
        re.compile(r"\bRESOLU" + r"TION-03\b"),
        re.compile(r"\bCP(?:0[1-9]|[12][0-9]|3[0-6])\b"),
        re.compile(r"\bwowu" + r"14877\b"),
        re.compile(r"\bL[789]\b"),
    ]
    for target_name, content in (("csv-inspector.html", html), ("csv_audit_core.mjs", core)):
        for pattern in banned_regexes:
            assert not pattern.search(content), f"Forbidden pattern {pattern.pattern!r} in {target_name}"


def test_js_demo_samples_match_bundled_csv_files_verbatim() -> None:
    core_uri = _CORE_PATH.resolve().as_uri()
    js_samples = _run_node_json(
        f"import {{ DEMO_CSV_SAMPLES }} from {json.dumps(core_uri)};"
        "console.log(JSON.stringify(DEMO_CSV_SAMPLES));"
    )
    for spec in load_demo_csv_sample_specs():
        name = spec["case_name"]
        assert name in js_samples
        early_text = spec["early_path"].read_text(encoding="utf-8").replace("\r\n", "\n")
        late_text = spec["late_path"].read_text(encoding="utf-8").replace("\r\n", "\n")
        assert js_samples[name]["early_csv"] == early_text
        assert js_samples[name]["late_csv"] == late_text


def test_python_vs_node_parity_across_all_scenarios(tmp_path: Path) -> None:
    scenarios: list[dict[str, Any]] = []

    # 1-3: Bundled synthetic teaching CSV pairs (TDX, TradingView, Python).
    for spec in load_demo_csv_sample_specs():
        scenarios.append(
            {
                "label": spec["case_name"],
                "early_path": spec["early_path"],
                "late_path": spec["late_path"],
                "opts": {"platform": spec["platform"], "case_name": spec["case_name"]},
            }
        )

    # 4: GBK + GB18030 TDX CSV with separate Date + Time columns and compact YYYYMMDD.
    gbk_early = tmp_path / "tdx_gbk_early.csv"
    gb18030_late = tmp_path / "tdx_gb18030_late.csv"
    gbk_early.write_text(
        "日期,时间,代码,买卖点,信号价\n"
        "20260105,09:35,SYNTH_B01,一买,20.00\n"
        "20260106,14:30,SYNTH_B01,一卖,22.50\n",
        encoding="gbk",
    )
    gb18030_late.write_text(
        "日期,时间,代码,买卖点,信号价\n"
        "20260105,09:35,SYNTH_B01,一买,20.00\n"
        "20260106,14:30,SYNTH_B01,一卖,22.50\n"
        "20260107,10:00,SYNTH_B01,二买,21.00\n",
        encoding="gb18030",
    )
    scenarios.append(
        {
            "label": "gbk_gb18030_dual_date_time",
            "early_path": gbk_early,
            "late_path": gb18030_late,
            "opts": {"platform": "auto"},
            "expect_encoding": ("gb18030", "gb18030"),
        }
    )

    # 5: UTF-8 BOM + compact YYYYMMDD HH:MM:SS (Python 3.10 compatibility edge).
    bom_early = tmp_path / "bom_early.csv"
    bom_late = tmp_path / "bom_late.csv"
    bom_early.write_text(
        "timestamp,kind,price\n20260105 09:35:20,B1,10.50\n",
        encoding="utf-8-sig",
    )
    bom_late.write_text(
        "timestamp,kind,price\n20260105 09:35:20,B1,10.50\n20260106 10:00,S1,12.00\n",
        encoding="utf-8-sig",
    )
    scenarios.append(
        {
            "label": "utf8_bom_compact_dt",
            "early_path": bom_early,
            "late_path": bom_late,
            "opts": {"platform": "auto"},
            "expect_encoding": ("utf-8-sig", "utf-8-sig"),
        }
    )

    # 6: Empty window via explicit cutoff before earliest row.
    ew_early = tmp_path / "ew_early.csv"
    ew_late = tmp_path / "ew_late.csv"
    ew_early.write_text("timestamp,kind,price\n2026-01-10T10:00:00Z,B1,10.0\n", encoding="utf-8")
    ew_late.write_text("timestamp,kind,price\n2026-01-10T10:00:00Z,B1,10.0\n", encoding="utf-8")
    scenarios.append(
        {
            "label": "empty_window_cutoff",
            "early_path": ew_early,
            "late_path": ew_late,
            "opts": {"cutoff_ts": "2026-01-01T00:00:00Z"},
        }
    )

    # 7: Header-only CSVs (empty window fail-closed).
    ho_early = tmp_path / "ho_early.csv"
    ho_late = tmp_path / "ho_late.csv"
    ho_early.write_text("timestamp,kind,price\n", encoding="utf-8")
    ho_late.write_text("timestamp,kind,price\n", encoding="utf-8")
    scenarios.append(
        {
            "label": "empty_window_header_only",
            "early_path": ho_early,
            "late_path": ho_late,
            "opts": {},
        }
    )

    # 8: signal_id tracking + timestamp_shift + mutated + disappeared + backfilled + causal_order_violation (with dedup).
    id_early = tmp_path / "id_early.csv"
    id_late = tmp_path / "id_late.csv"
    id_early.write_text(
        "timestamp,signal_id,kind,price,confirm_ts\n"
        "2026-01-05T10:00:00Z,ID-1,B1,50.0,2026-01-05T10:05:00Z\n"
        "2026-01-06T10:00:00Z,ID-2,S1,55.0,2026-01-06T10:05:00Z\n"
        "2026-01-07T10:00:00Z,ID-3,B2,52.0,2026-01-07T09:55:00Z\n"
        "2026-01-08T10:00:00Z,ID-4,S2,58.0,2026-01-08T10:05:00Z\n"
        "2026-01-08T12:00:00Z,,B3,61.0,2026-01-08T12:05:00Z\n",
        encoding="utf-8",
    )
    id_late.write_text(
        "timestamp,signal_id,kind,price,confirm_ts\n"
        "2026-01-05T11:00:00Z,ID-1,S1,51.0,2026-01-05T11:05:00Z\n"
        "2026-01-06T10:00:00Z,ID-2,S1,56.5,2026-01-06T10:05:00Z\n"
        "2026-01-07T10:00:00Z,ID-3,B2,52.0,2026-01-07T09:55:00Z\n"
        "2026-01-06T15:00:00Z,ID-5,B1,53.0,2026-01-06T15:05:00Z\n"
        "2026-01-08T12:00:00Z,,B3,61.0,2026-01-08T12:05:00Z\n",
        encoding="utf-8",
    )
    scenarios.append(
        {
            "label": "signal_id_mixed_and_causal_violation",
            "early_path": id_early,
            "late_path": id_late,
            "opts": {"platform": "python"},
        }
    )

    # 9: Tab-delimited UNIX epoch seconds vs milliseconds with column overrides.
    tsv_early = tmp_path / "tsv_early.tsv"
    tsv_late = tmp_path / "tsv_late.tsv"
    tsv_early.write_text(
        "bar_epoch\tsig_label\texec_px\tlock_epoch\n"
        "1767607200\tBUY\t100.0\t1767607500\n"
        "1767693600\tSELL\t105.0\t1767693900\n",
        encoding="utf-8",
    )
    tsv_late.write_text(
        "bar_epoch\tsig_label\texec_px\tlock_epoch\n"
        "1767607200000\tBUY\t100.0\t1767607500000\n"
        "1767693600000\tSELL\t105.0\t1767693900000\n",
        encoding="utf-8",
    )
    scenarios.append(
        {
            "label": "tsv_unix_epoch_overrides",
            "early_path": tsv_early,
            "late_path": tsv_late,
            "opts": {
                "ts_col": "bar_epoch",
                "kind_col": "sig_label",
                "price_col": "exec_px",
                "confirm_ts_col": "lock_epoch",
            },
        }
    )

    # 10-11: Semicolon-delimited price_tol fail vs pass boundary.
    semi_early = tmp_path / "semi_early.csv"
    semi_late = tmp_path / "semi_late.csv"
    semi_early.write_text("ts;signal;price\n2026-01-05 10:00;B1;10.0000\n", encoding="utf-8")
    semi_late.write_text("ts;signal;price\n2026-01-05 10:00;B1;10.0005\n", encoding="utf-8")
    scenarios.append(
        {
            "label": "semicolon_tol_fail",
            "early_path": semi_early,
            "late_path": semi_late,
            "opts": {"price_tol": 1e-4},
        }
    )
    scenarios.append(
        {
            "label": "semicolon_tol_pass",
            "early_path": semi_early,
            "late_path": semi_late,
            "opts": {"price_tol": 1e-3},
        }
    )

    payload_for_node = [
        {
            "label": s["label"],
            "early_path": str(s["early_path"]),
            "late_path": str(s["late_path"]),
            "early_file": s["early_path"].name,
            "late_file": s["late_path"].name,
            "opts": s["opts"],
        }
        for s in scenarios
    ]
    manifest_path = tmp_path / "scenarios.json"
    manifest_path.write_text(json.dumps(payload_for_node), encoding="utf-8")

    core_uri = _CORE_PATH.resolve().as_uri()
    js_results = _run_node_json(
        f"""
        import fs from "node:fs";
        import {{ auditCsvBuffers }} from {json.dumps(core_uri)};
        const specs = JSON.parse(fs.readFileSync({json.dumps(str(manifest_path))}, "utf-8"));
        const out = [];
        for (const spec of specs) {{
          const eb = new Uint8Array(fs.readFileSync(spec.early_path));
          const lb = new Uint8Array(fs.readFileSync(spec.late_path));
          const res = await auditCsvBuffers(eb, lb, {{
            ...spec.opts,
            early_file: spec.early_file,
            late_file: spec.late_file,
          }});
          out.push({{
            label: spec.label,
            summary: res.summary,
            early_encoding: res.early_meta.encoding,
            late_encoding: res.late_meta.encoding,
          }});
        }}
        console.log(JSON.stringify(out));
        """
    )

    js_by_label = {item["label"]: item for item in js_results}
    for s in scenarios:
        py_summary = audit_csv_snapshots(s["early_path"], s["late_path"], **s["opts"]).to_dict()
        js_entry = js_by_label[s["label"]]
        js_summary = js_entry["summary"]
        for field in _PARITY_FIELDS:
            assert js_summary[field] == py_summary[field], (
                f"Parity mismatch in scenario {s['label']!r} field {field!r}: "
                f"JS={js_summary[field]!r} vs PY={py_summary[field]!r}"
            )
        if "expect_encoding" in s:
            assert (js_entry["early_encoding"], js_entry["late_encoding"]) == s["expect_encoding"]


def test_js_sha256_fallback_canonical_json_and_invalid_date_rejection() -> None:
    core_uri = _CORE_PATH.resolve().as_uri()
    samples = [
        "",
        "hello",
        "缠论防重绘体检",
        "a" * 200,
    ]
    sample_obj = {"z": 1, "a": "缠", "nested": [{"b": -0.0, "a": True}]}
    js_out = _run_node_json(
        f"""
        import {{ sha256HexFallback, canonicalJsonString, parseTimestampToMicros }} from {json.dumps(core_uri)};
        const enc = new TextEncoder();
        const hashes = {json.dumps(samples, ensure_ascii=False)}.map((s) => sha256HexFallback(enc.encode(s)));
        const canon = canonicalJsonString({json.dumps(sample_obj, ensure_ascii=False)});
        let badDateRejected = false;
        try {{
          parseTimestampToMicros("2026-02-30");
        }} catch {{
          badDateRejected = true;
        }}
        console.log(JSON.stringify({{ hashes, canon, badDateRejected }}));
        """
    )
    expected_hashes = [sha256_hex(s.encode("utf-8")) for s in samples]
    assert js_out["hashes"] == expected_hashes
    assert js_out["canon"] == canonical_json_dumps(sample_obj)
    assert js_out["badDateRejected"] is True
