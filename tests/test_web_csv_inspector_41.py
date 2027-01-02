"""Cross-language (Python vs Browser JS) parity, cryptographic digest, and offline hygiene tests for WO41."""

from __future__ import annotations

import ast
import json
import math
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from chanlun_bench.canonical import (
    canonical_json_dumps,
    sha256_hex,
    verify_blind_commit,
)
from chanlun_bench.csv_audit import (
    _format_utc_iso,
    audit_csv_snapshots,
    build_csv_audit_manifest,
    build_csv_audit_scorecard,
    load_csv_signals,
    load_demo_csv_sample_specs,
    parse_timestamp,
)
from chanlun_bench.report import DEMO_SALT_HEX

_REPO_ROOT = Path(__file__).resolve().parent.parent
_WEB_DIR = _REPO_ROOT / "docs" / "web"
_HTML_PATH = _WEB_DIR / "csv-inspector.html"
_CORE_PATH = _WEB_DIR / "csv_audit_core.mjs"

_EXPECTED_SUITE_SCORECARD_SHA256 = (
    "4fd4120cea790b2ab44ee03de623a33df75029d0ee6593aea25175377bd9e97d"
)
_EXPECTED_SUITE_COMMITMENT_SHA256 = (
    "7578f857d3f8263e0f15b45ecda73080e7b4814e55f21b10650b23a9042d3ed7"
)
_FIXED_PARITY_SALT_HEX = "5a" * 32

_PARITY_FIELDS = (
    "platform",
    "cutoff_ts",
    "price_tol",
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
    "early_sha256",
    "later_sha256",
    "scorecard_sha256",
    "commitment_sha256",
    "payload_sha256",
    "defects",
)


def _require(cond: object, msg: str = "WO41 verification requirement failed") -> None:
    """Explicit assertion guard that stays active even under `python -O` without pytest."""
    if not cond:
        raise AssertionError(msg)


def _require_node() -> str:
    node = shutil.which("node")
    if not node:
        raise AssertionError("Node.js is required to execute WO41 Python-vs-JS parity tests.")
    return node


def _run_node_json(script: str, stdin_text: str | None = None) -> Any:
    node = _require_node()
    proc = subprocess.run(
        [node, "--input-type=module", "-e", script],
        cwd=str(_REPO_ROOT),
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    _require(
        proc.returncode == 0,
        f"Node failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
    )
    return json.loads(proc.stdout)


def _extract_core_block(text: str, label: str) -> str:
    begin = "/* CSV_AUDIT_CORE_BEGIN */"
    end = "/* CSV_AUDIT_CORE_END */"
    _require(begin in text and end in text, f"Missing core markers in {label}")
    start = text.index(begin)
    stop = text.index(end) + len(end)
    return text[start:stop]


def _validate_html_and_core_security(html: str, core: str) -> None:
    """Validate single-source parity, offline CSP, zero external CDN/network, and local APIs."""
    _require(
        _extract_core_block(html, "csv-inspector.html")
        == _extract_core_block(core, "csv_audit_core.mjs"),
        "Core block mismatch between csv-inspector.html and csv_audit_core.mjs",
    )

    _require('http-equiv="Content-Security-Policy"' in html, "Missing CSP meta tag")
    _require("default-src 'none'" in html, "Missing default-src 'none' in CSP")
    _require("connect-src 'none'" in html, "Missing connect-src 'none' in CSP")
    _require("font-src 'none'" in html, "Missing font-src 'none' in CSP")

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
        _require(
            not pattern.search(html),
            f"Forbidden external/network pattern {pattern.pattern!r} in HTML",
        )
        _require(
            not pattern.search(core),
            f"Forbidden external/network pattern {pattern.pattern!r} in core",
        )

    for api in ("new FileReader()", "new TextDecoder(", "gb18030", "crypto.subtle.digest"):
        _require(api in html, f"Expected local API {api!r} in HTML")


def test_wo41_test_module_has_zero_bare_asserts() -> None:
    source = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(Path(__file__)))
    bare_asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
    explicit_raises = [node for node in ast.walk(tree) if isinstance(node, ast.Raise)]
    _require(
        len(bare_asserts) == 0,
        f"Expected 0 bare ast.Assert nodes, found {len(bare_asserts)}",
    )
    _require(len(explicit_raises) >= 1, "Expected explicit raise guard in test module")


def test_web_inspector_zero_external_cdn_and_strict_offline_csp() -> None:
    _require(_HTML_PATH.is_file(), "Missing docs/web/csv-inspector.html")
    _require(_CORE_PATH.is_file(), "Missing docs/web/csv_audit_core.mjs")

    html = _HTML_PATH.read_text(encoding="utf-8")
    core = _CORE_PATH.read_text(encoding="utf-8")
    _validate_html_and_core_security(html, core)

    # Negative tamper check: injecting an external <script src=...> MUST raise AssertionError
    # even when invoked directly under `python -O` outside pytest's AST rewriter.
    tampered_html = html.replace(
        "</body>",
        '<script src="https://evil.example/payload.js"></script></body>',
    )
    blocked = False
    try:
        _validate_html_and_core_security(tampered_html, core)
    except AssertionError:
        blocked = True
    _require(blocked, "Security validator failed to reject injected external <script src=...>")


def test_web_inspector_inline_script_syntax_and_i18n_dom_closure() -> None:
    html = _HTML_PATH.read_text(encoding="utf-8")
    m = re.search(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    _require(m is not None, "Missing inline <script> block")
    inline_js = m.group(1) if m is not None else ""

    with tempfile.TemporaryDirectory() as tmp_dir:
        js_file = Path(tmp_dir) / "inline_check.js"
        js_file.write_text(inline_js, encoding="utf-8")
        node = _require_node()
        proc = subprocess.run(
            [node, "--check", str(js_file)],
            capture_output=True,
            text=True,
            check=False,
        )
        _require(proc.returncode == 0, f"Inline JS syntax error:\n{proc.stderr}")

    # Verify all $("id") references in JS exist in HTML markup.
    html_ids = set(re.findall(r'\bid="([^"]+)"', html))
    js_ids = set(re.findall(r'\$\("([^"]+)"\)', inline_js))
    missing_ids = sorted(js_ids - html_ids)
    _require(not missing_ids, f"Unmatched DOM IDs referenced by JS: {missing_ids}")

    # Verify I18N.zh and I18N.en recursive key sets match 100%.
    i18n_match = re.search(r"const I18N = (\{.*?\n    \});", inline_js, flags=re.DOTALL)
    _require(i18n_match is not None, "Could not locate I18N dictionary in HTML")
    i18n_expr = i18n_match.group(1) if i18n_match is not None else "{}"
    key_check = _run_node_json(
        f"""
        const i18n = ({i18n_expr});
        function collectKeys(obj, prefix = "") {{
          const out = [];
          for (const k of Object.keys(obj).sort()) {{
            const path = prefix ? `${{prefix}}.${{k}}` : k;
            const v = obj[k];
            if (v && typeof v === "object" && !Array.isArray(v)) {{
              out.push(...collectKeys(v, path));
            }} else {{
              out.push(path);
            }}
          }}
          return out;
        }}
        console.log(JSON.stringify({{
          zh: collectKeys(i18n.zh),
          en: collectKeys(i18n.en),
        }}));
        """
    )
    _require(
        key_check["zh"] == key_check["en"] and len(key_check["zh"]) >= 70,
        f"I18N key mismatch between zh ({len(key_check['zh'])}) and en ({len(key_check['en'])})",
    )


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
        "CHANPROOF_BLIND_COMMIT_V1",
        "PASS",
        "REPAINT DETECTED",
        "EMPTY WINDOW",
        "tdx_zig_repaint_demo",
        "tradingview_pine_lookahead_demo",
        "python_causal_clean_demo",
    ]
    for token in required_tokens:
        _require(token in html, f"Missing required token {token!r} in HTML")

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
            _require(
                not pattern.search(content),
                f"Forbidden pattern {pattern.pattern!r} in {target_name}",
            )


def test_js_demo_samples_match_bundled_csv_files_verbatim() -> None:
    core_uri = _CORE_PATH.resolve().as_uri()
    js_samples = _run_node_json(
        f"import {{ DEMO_CSV_SAMPLES }} from {json.dumps(core_uri)};"
        "console.log(JSON.stringify(DEMO_CSV_SAMPLES));"
    )
    for spec in load_demo_csv_sample_specs():
        name = spec["case_name"]
        _require(name in js_samples, f"Missing demo sample {name!r} in DEMO_CSV_SAMPLES")
        early_text = spec["early_path"].read_text(encoding="utf-8").replace("\r\n", "\n")
        late_text = spec["late_path"].read_text(encoding="utf-8").replace("\r\n", "\n")
        _require(js_samples[name]["early_csv"] == early_text, f"Early CSV mismatch for {name}")
        _require(js_samples[name]["late_csv"] == late_text, f"Late CSV mismatch for {name}")


def test_bundled_demo_suite_and_blind_commit_digests_match_v021() -> None:
    """[P0-2] Verify multi-sample scorecard_sha256 & commitment_sha256 match Python v0.2.1."""
    specs = load_demo_csv_sample_specs()
    py_summaries = []
    py_single_digests: dict[str, tuple[str, str]] = {}
    for sp in specs:
        s = audit_csv_snapshots(
            sp["early_path"],
            sp["late_path"],
            platform=sp["platform"],
            case_name=sp["case_name"],
        )
        py_summaries.append(s)
        sc1 = build_csv_audit_scorecard([s], mode="demo")
        mf1 = build_csv_audit_manifest(sc1, mode="demo")
        py_single_digests[sp["case_name"]] = (
            sc1["scorecard_sha256"],
            mf1["commitment"]["commitment_sha256"],
        )

    py_suite_sc = build_csv_audit_scorecard(py_summaries, mode="demo")
    py_suite_mf = build_csv_audit_manifest(py_suite_sc, mode="demo")
    _require(
        py_suite_sc["scorecard_sha256"] == _EXPECTED_SUITE_SCORECARD_SHA256,
        f"Unexpected Python baseline scorecard_sha256: {py_suite_sc['scorecard_sha256']}",
    )
    _require(
        py_suite_mf["commitment"]["commitment_sha256"] == _EXPECTED_SUITE_COMMITMENT_SHA256,
        f"Unexpected Python baseline commitment_sha256: {py_suite_mf['commitment']['commitment_sha256']}",
    )

    custom_salt = "ab" * 32
    py_custom_mf = build_csv_audit_manifest(py_suite_sc, salt_hex=custom_salt, mode="demo")

    core_uri = _CORE_PATH.resolve().as_uri()
    js_out = _run_node_json(
        f"""
        import {{
          DEMO_SALT_HEX,
          runBundledDemoSuite,
          verifyBlindCommit,
          parseSaltHex,
        }} from {json.dumps(core_uri)};
        const suite = await runBundledDemoSuite();
        const customSuite = await runBundledDemoSuite({{ salt_hex: {json.dumps(custom_salt)} }});
        const verifiedDemo = await verifyBlindCommit(
          suite.manifest.payload,
          DEMO_SALT_HEX,
          suite.commitment_sha256
        );
        const tamperRejected = !(await verifyBlindCommit(
          suite.manifest.payload,
          DEMO_SALT_HEX,
          "0".repeat(64)
        ));
        let badSaltRejected = false;
        try {{
          parseSaltHex("1234");
        }} catch {{
          badSaltRejected = true;
        }}
        console.log(JSON.stringify({{
          demo_salt_hex: DEMO_SALT_HEX,
          suite_scorecard: suite.scorecard,
          suite_manifest: suite.manifest,
          suite_sc: suite.scorecard_sha256,
          suite_cm: suite.commitment_sha256,
          custom_cm: customSuite.commitment_sha256,
          custom_non_prod_flag: customSuite.manifest.non_production_demo_salt,
          singles: Object.fromEntries(
            suite.items.map((it) => [
              it.summary.case_name,
              [it.scorecard_sha256, it.commitment_sha256],
            ])
          ),
          verifiedDemo,
          tamperRejected,
          badSaltRejected,
        }}));
        """
    )

    _require(js_out["demo_salt_hex"] == DEMO_SALT_HEX, "DEMO_SALT_HEX mismatch")
    _require(
        js_out["suite_sc"] == _EXPECTED_SUITE_SCORECARD_SHA256,
        f"JS suite scorecard_sha256 mismatch: {js_out['suite_sc']}",
    )
    _require(
        js_out["suite_cm"] == _EXPECTED_SUITE_COMMITMENT_SHA256,
        f"JS suite commitment_sha256 mismatch: {js_out['suite_cm']}",
    )
    _require(js_out["suite_scorecard"] == py_suite_sc, "Full 3-sample scorecard object mismatch")
    _require(js_out["suite_manifest"] == py_suite_mf, "Full 3-sample manifest object mismatch")
    _require(
        js_out["custom_cm"] == py_custom_mf["commitment"]["commitment_sha256"],
        "Custom salt commitment_sha256 mismatch",
    )
    _require(js_out["custom_non_prod_flag"] is False, "non_production_demo_salt should be False with custom salt")
    _require(
        verify_blind_commit(js_out["suite_manifest"]["payload"], DEMO_SALT_HEX, js_out["suite_cm"]),
        "Python verify_blind_commit failed on JS manifest",
    )
    _require(js_out["verifiedDemo"] is True, "JS verifyBlindCommit failed on valid commitment")
    _require(js_out["tamperRejected"] is True, "JS verifyBlindCommit did not reject tampered digest")
    _require(js_out["badSaltRejected"] is True, "JS parseSaltHex did not reject invalid salt")

    for case_name, expected_pair in py_single_digests.items():
        actual_pair = tuple(js_out["singles"][case_name])
        _require(
            actual_pair == expected_pair,
            f"Single demo digest mismatch for {case_name}: JS={actual_pair} vs PY={expected_pair}",
        )


def test_canonical_json_and_python_float_repr_bit_exact_parity() -> None:
    """[P0-1] Verify canonicalJsonString & pythonFloatRepr across 500+ extreme IEEE-754 floats."""
    rng = random.Random(20270102)
    probes: list[float] = [
        0.0,
        -0.0,
        1.0,
        -1.0,
        5.0,
        -5.0,
        1e-3,
        1e-4,
        9.999999999999999e-5,
        1e-5,
        1e-6,
        1e-7,
        1e-8,
        1e-12,
        1e-20,
        1e-100,
        1e-308,
        5e-324,
        0.123456,
        -0.123456,
        1e15,
        1.5e15,
        9007199254740991.0,
        9007199254740992.0,
        1e16,
        1.5e16,
        1.23456789e16,
        1e20,
        1e21,
        1.5e21,
        1e100,
        1.7976931348623157e308,
    ]
    for _ in range(500):
        bits = rng.getrandbits(64)
        val = struct.unpack(">d", struct.pack(">Q", bits))[0]
        if math.isfinite(val):
            probes.append(val)

    items = [
        {
            "hex": struct.pack(">d", v).hex(),
            "canon": canonical_json_dumps(v),
            "py_float_json": json.dumps(float(v)),
        }
        for v in probes
    ]

    core_uri = _CORE_PATH.resolve().as_uri()
    js_check = _run_node_json(
        f"""
        import fs from "node:fs";
        import {{ canonicalJsonString, pythonFloatRepr }} from {json.dumps(core_uri)};
        const items = JSON.parse(fs.readFileSync(0, "utf-8"));
        const buf = new ArrayBuffer(8);
        const view = new DataView(buf);
        const failures = [];
        for (const item of items) {{
          for (let i = 0; i < 8; i++) {{
            view.setUint8(i, parseInt(item.hex.slice(i * 2, i * 2 + 2), 16));
          }}
          const v = view.getFloat64(0, false);
          const jsCanon = canonicalJsonString(v);
          const jsFloat = pythonFloatRepr(v);
          if (jsCanon !== item.canon || jsFloat !== item.py_float_json) {{
            failures.push({{ hex: item.hex, v, jsCanon, pyCanon: item.canon, jsFloat, pyFloat: item.py_float_json }});
          }}
        }}
        console.log(JSON.stringify({{ count: items.length, failures }}));
        """,
        stdin_text=json.dumps(items),
    )
    _require(
        js_check["failures"] == [],
        f"Float serialization parity failures: {js_check['failures'][:5]}",
    )


def test_ieee754_banker_rounding_py_repr_and_parser_boundaries() -> None:
    """[P1-2], [P1-3], [P2-1] Direct unit verification of rounding, repr(), ISO-8601, and PEP-515."""
    rounding_probes = [
        100.1234565,
        1.0000015,
        10.1234505,
        10.1234515,
        1.25e-5,
        0.0,
        -0.0,
        -1e-9,
        -5e-7,
        -1.5e-6,
        999999999.1234565,
    ]
    rounding_expected = [
        {
            "hex": struct.pack(">d", x).hex(),
            "round_canon": canonical_json_dumps(round(x, 6)),
            "fmt6": f"{x:.6f}",
        }
        for x in rounding_probes
    ]

    repr_probes = [
        "",
        "Entry 'Long'",
        'Exit "Short"',
        """Mixed 'single' and "double" quotes""",
        "ID-'2'\\slash",
        "tab\tnewline\ncr\rnull\x00del\x7f",
        "nbsp\xa0zwsp\u200bbom\ufeffls\u2028",
        "缠论一买 🚀",
    ]
    repr_expected = [{"s": s, "r": repr(s)} for s in repr_probes]

    ts_probes = [
        "20260105T100000Z",
        "20260105T180000+0800",
        "2026-01-05T100000Z",
        "2026-01-05T10:00:00,500000+08:00",
        "2026-01-05T10:00:00,123Z",
        "2026-01-05T10:00:00.123456789Z",
        "2026-W02-1T10:00:00Z",
        "2026W021T100000Z",
        "2025-W53-1",
        "2026-W53-1",
        "2026-0105T10:00:00",
        "2026-01-05T10:0000",
        "2026-02-30",
        "2026-01",
    ]
    py311_extended_iso = {
        "20260105T100000Z": "2026-01-05T10:00:00Z",
        "20260105T180000+0800": "2026-01-05T10:00:00Z",
        "2026-01-05T100000Z": "2026-01-05T10:00:00Z",
        "2026-01-05T10:00:00,500000+08:00": "2026-01-05T02:00:00.500000Z",
        "2026-01-05T10:00:00,123Z": "2026-01-05T10:00:00.123000Z",
        "2026-01-05T10:00:00.123456789Z": "2026-01-05T10:00:00.123456Z",
        "2026-W02-1T10:00:00Z": "2026-01-05T10:00:00Z",
        "2026W021T100000Z": "2026-01-05T10:00:00Z",
        "2026-W53-1": "2026-12-28T00:00:00Z",
    }
    ts_expected = []
    for raw_ts in ts_probes:
        if sys.version_info < (3, 11) and raw_ts in py311_extended_iso:
            ts_expected.append({"raw": raw_ts, "ok": True, "iso": py311_extended_iso[raw_ts]})
            continue
        try:
            iso = _format_utc_iso(parse_timestamp(raw_ts))
            ts_expected.append({"raw": raw_ts, "ok": True, "iso": iso})
        except ValueError:
            ts_expected.append({"raw": raw_ts, "ok": False, "iso": None})

    price_cells = [
        "1_000.5",
        "1_000_000",
        "+1_2.3_4e-0_5",
        "1,000.5",
        "-0.00",
        "_100",
        "100_",
        "1_.5",
        "1._5",
        "1__0",
        "1e_5",
        "NaN",
        "Infinity",
        "-inf",
    ]
    price_expected = []
    with tempfile.TemporaryDirectory() as tmp_dir:
        p_csv = Path(tmp_dir) / "p.csv"
        for cell in price_cells:
            p_csv.write_text(f'timestamp,kind,price\n2026-01-05T10:00:00Z,B1,"{cell}"\n', encoding="utf-8")
            try:
                rows, _, _ = load_csv_signals(p_csv)
                price_expected.append({"cell": cell, "ok": True, "val": rows[0].price})
            except ValueError:
                price_expected.append({"cell": cell, "ok": False, "val": None})

    core_uri = _CORE_PATH.resolve().as_uri()
    js_res = _run_node_json(
        f"""
        import fs from "node:fs";
        import {{
          roundHalfToEven,
          fmt6,
          canonicalJsonString,
          pyReprStr,
          parseTimestampToMicros,
          formatUtcIso,
          parseCsvSignalsFromText,
        }} from {json.dumps(core_uri)};
        const data = JSON.parse(fs.readFileSync(0, "utf-8"));
        const buf = new ArrayBuffer(8);
        const view = new DataView(buf);
        const errors = [];

        for (const item of data.rounding) {{
          for (let i = 0; i < 8; i++) view.setUint8(i, parseInt(item.hex.slice(i * 2, i * 2 + 2), 16));
          const x = view.getFloat64(0, false);
          const rCanon = canonicalJsonString(roundHalfToEven(x, 6));
          const f6 = fmt6(x);
          if (rCanon !== item.round_canon || f6 !== item.fmt6) {{
            errors.push({{ kind: "round", x, rCanon, f6, expected: item }});
          }}
        }}

        for (const item of data.reprs) {{
          const r = pyReprStr(item.s);
          if (r !== item.r) {{
            errors.push({{ kind: "repr", s: item.s, r, expected: item.r }});
          }}
        }}

        for (const item of data.timestamps) {{
          let ok = false;
          let iso = null;
          try {{
            iso = formatUtcIso(parseTimestampToMicros(item.raw));
            ok = true;
          }} catch {{
            ok = false;
          }}
          if (ok !== item.ok || (ok && iso !== item.iso)) {{
            errors.push({{ kind: "ts", raw: item.raw, ok, iso, expected: item }});
          }}
        }}

        for (const item of data.prices) {{
          let ok = false;
          let val = null;
          const csvText = `timestamp,kind,price\\n2026-01-05T10:00:00Z,B1,"${{item.cell}}"\\n`;
          try {{
            const parsed = parseCsvSignalsFromText(csvText, "p.csv");
            ok = true;
            val = parsed.rows[0].price;
          }} catch {{
            ok = false;
          }}
          if (ok !== item.ok || (ok && val !== item.val)) {{
            errors.push({{ kind: "price", cell: item.cell, ok, val, expected: item }});
          }}
        }}

        console.log(JSON.stringify({{ errors }}));
        """,
        stdin_text=json.dumps(
            {
                "rounding": rounding_expected,
                "reprs": repr_expected,
                "timestamps": ts_expected,
                "prices": price_expected,
            }
        ),
    )
    _require(js_res["errors"] == [], f"Boundary parity mismatches: {js_res['errors']}")


def test_python_vs_node_parity_across_all_scenarios() -> None:
    with tempfile.TemporaryDirectory() as raw_tmp:
        tmp_path = Path(raw_tmp)
        scenarios: list[dict[str, Any]] = []

        # 1-3: Bundled synthetic teaching CSV pairs (TDX, TradingView, Python) in demo mode.
        for spec in load_demo_csv_sample_specs():
            scenarios.append(
                {
                    "label": spec["case_name"],
                    "early_path": spec["early_path"],
                    "late_path": spec["late_path"],
                    "opts": {"platform": spec["platform"], "case_name": spec["case_name"]},
                    "mode": "demo",
                    "salt_hex": None,
                }
            )

        # 4: GBK + CRLF and GB18030 + CRLF TDX CSV with separate Date + Time columns.
        gbk_early = tmp_path / "tdx_gbk_early.csv"
        gb18030_late = tmp_path / "tdx_gb18030_late.csv"
        gbk_early.write_bytes(
            (
                "日期,时间,代码,买卖点,信号价\r\n"
                "20260105,09:35,SYNTH_B01,一买,20.00\r\n"
                "20260106,14:30,SYNTH_B01,一卖,22.50\r\n"
            ).encode("gbk")
        )
        gb18030_late.write_bytes(
            (
                "日期,时间,代码,买卖点,信号价\r\n"
                "20260105,09:35,SYNTH_B01,一买,20.00\r\n"
                "20260106,14:30,SYNTH_B01,一卖,22.50\r\n"
                "20260107,10:00,SYNTH_B01,二买,21.00\r\n"
            ).encode("gb18030")
        )
        scenarios.append(
            {
                "label": "gbk_gb18030_crlf_dual_date_time",
                "early_path": gbk_early,
                "late_path": gb18030_late,
                "opts": {"platform": "auto"},
                "expect_encoding": ("gb18030", "gb18030"),
            }
        )

        # 5: UTF-8 BOM + compact YYYYMMDD HH:MM:SS.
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

        # 8: signal_id tracking + timestamp_shift + mutated + disappeared + backfilled + causal_order_violation.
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
            "1767607200000\tBUY\t100.0\t1767693900000\n"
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

        # 10-11: Semicolon-delimited price_tol fail vs pass boundary (including 1e-6 scientific notation).
        semi_early = tmp_path / "semi_early.csv"
        semi_late = tmp_path / "semi_late.csv"
        semi_early.write_text("ts;signal;price\n2026-01-05 10:00;B1;10.0000\n", encoding="utf-8")
        semi_late.write_text("ts;signal;price\n2026-01-05 10:00;B1;10.0005\n", encoding="utf-8")
        scenarios.append(
            {
                "label": "semicolon_tol_fail_1e5",
                "early_path": semi_early,
                "late_path": semi_late,
                "opts": {"price_tol": 1e-5},
            }
        )
        scenarios.append(
            {
                "label": "semicolon_tol_pass_1e3",
                "early_path": semi_early,
                "late_path": semi_late,
                "opts": {"price_tol": 1e-3},
            }
        )

        # 12: [P1-2] IEEE-754 half-to-even rounding & -0.00 formatting inside defect summaries.
        rnd_early = tmp_path / "rnd_early.csv"
        rnd_late = tmp_path / "rnd_late.csv"
        rnd_early.write_text(
            "timestamp,kind,price\n"
            "2026-01-05T10:00:00Z,B1,100.1234565\n"
            "2026-01-05T11:00:00Z,B2,1.0000015\n"
            "2026-01-05T12:00:00Z,B3,10.1234505\n"
            "2026-01-05T13:00:00Z,B4,-0.00\n",
            encoding="utf-8",
        )
        rnd_late.write_text(
            "timestamp,kind,price\n"
            "2026-01-05T10:00:00Z,B1,10.1234515\n"
            "2026-01-05T11:00:00Z,B2,0.0000125\n"
            "2026-01-05T13:00:00Z,B4,1.0\n",
            encoding="utf-8",
        )
        scenarios.append(
            {
                "label": "ieee754_banker_rounding_and_neg_zero_defects",
                "early_path": rnd_early,
                "late_path": rnd_late,
                "opts": {},
            }
        )

        # 13: [P1-3] Single quotes, double quotes, mixed quotes, and backslashes in kind & signal_id.
        q_early = tmp_path / "quotes_early.csv"
        q_late = tmp_path / "quotes_late.csv"
        q_early.write_text(
            "timestamp,signal_id,kind,price\n"
            "2026-01-05T10:00:00Z,ID-'1',\"Entry 'Long'\",10.0\n"
            "2026-01-05T11:00:00Z,\"ID-\"\"2\"\"\",\"Kind 'A' \"\"B\"\"\",20.0\n"
            "2026-01-05T12:00:00Z,ID-\\3,Back\\Slash,30.0\n"
            "2026-01-05T13:00:00Z,,\"NoId 'Early'\",40.0\n",
            encoding="utf-8",
        )
        q_late.write_text(
            "timestamp,signal_id,kind,price\n"
            "2026-01-05T10:00:00Z,ID-'1',\"Exit 'Short'\",10.0\n"
            "2026-01-05T11:05:00Z,\"ID-\"\"2\"\"\",\"Kind 'C'\",20.0\n"
            "2026-01-05T12:30:00Z,ID-'4',Backfilled,25.0\n"
            "2026-01-05T13:00:00Z,,\"NoId 'Late'\",40.0\n",
            encoding="utf-8",
        )
        scenarios.append(
            {
                "label": "repr_quote_and_backslash_escaping",
                "early_path": q_early,
                "late_path": q_late,
                "opts": {"platform": "python"},
            }
        )

        # 14a: PEP-515 underscored prices (all Python 3.10-3.13 runtimes).
        pep_early = tmp_path / "pep_early.csv"
        pep_late = tmp_path / "pep_late.csv"
        pep_early.write_text(
            "timestamp,kind,price\n"
            "2026-01-05T10:00:00Z,B1,1_000.5\n"
            "2026-01-05T10:00:00.500000Z,S1,2_500.25\n",
            encoding="utf-8",
        )
        pep_late.write_text(
            "timestamp,kind,price\n"
            "2026-01-05T10:00:00Z,B1,1000.50\n"
            "2026-01-05T10:00:00.500000Z,S1,2500.25\n",
            encoding="utf-8",
        )
        scenarios.append(
            {
                "label": "pep515_underscored_prices",
                "early_path": pep_early,
                "late_path": pep_late,
                "opts": {},
            }
        )

        # 14b: [P2-1] Python 3.11+ extended ISO-8601 (compact 20260105T100000Z & comma microseconds).
        if sys.version_info >= (3, 11):
            p2_early = tmp_path / "p2_early.csv"
            p2_late = tmp_path / "p2_late.csv"
            p2_early.write_text(
                "timestamp,kind,price\n"
                "20260105T100000Z,B1,1_000.5\n"
                '"2026-01-05T18:00:00,500000+08:00",S1,2_500.25\n',
                encoding="utf-8",
            )
            p2_late.write_text(
                "timestamp,kind,price\n"
                "2026-01-05T10:00:00Z,B1,1000.50\n"
                '"20260105T100000,500000Z",S1,2500.25\n',
                encoding="utf-8",
            )
            scenarios.append(
                {
                    "label": "compact_iso_comma_micros_and_pep515_prices",
                    "early_path": p2_early,
                    "late_path": p2_late,
                    "opts": {},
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
                "mode": s.get("mode", "standard"),
                "salt_hex": s.get("salt_hex", _FIXED_PARITY_SALT_HEX),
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
                mode: spec.mode,
                salt_hex: spec.salt_hex,
              }});
              out.push({{
                label: spec.label,
                record: {{
                  ...res.summary,
                  early_sha256: res.summary.early_csv_sha256,
                  later_sha256: res.summary.late_csv_sha256,
                  scorecard_sha256: res.scorecard_sha256,
                  commitment_sha256: res.commitment_sha256,
                  payload_sha256: res.manifest.commitment.payload_sha256,
                }},
                scorecard: res.scorecard,
                manifest: res.manifest,
                early_encoding: res.early_meta.encoding,
                late_encoding: res.late_meta.encoding,
              }});
            }}
            console.log(JSON.stringify(out));
            """
        )

        js_by_label = {item["label"]: item for item in js_results}
        for s in scenarios:
            mode = s.get("mode", "standard")
            salt_hex = s.get("salt_hex", _FIXED_PARITY_SALT_HEX)
            py_summary_obj = audit_csv_snapshots(s["early_path"], s["late_path"], **s["opts"])
            py_summary = py_summary_obj.to_dict()
            py_scorecard = build_csv_audit_scorecard([py_summary_obj], mode=mode)
            py_manifest = build_csv_audit_manifest(py_scorecard, salt_hex=salt_hex, mode=mode)
            py_record = {
                **py_summary,
                "early_sha256": py_summary["early_csv_sha256"],
                "later_sha256": py_summary["late_csv_sha256"],
                "scorecard_sha256": py_scorecard["scorecard_sha256"],
                "commitment_sha256": py_manifest["commitment"]["commitment_sha256"],
                "payload_sha256": py_manifest["commitment"]["payload_sha256"],
            }

            js_entry = js_by_label[s["label"]]
            js_record = js_entry["record"]
            for field in _PARITY_FIELDS:
                _require(
                    js_record[field] == py_record[field],
                    f"Parity mismatch in scenario {s['label']!r} field {field!r}: "
                    f"JS={js_record[field]!r} vs PY={py_record[field]!r}",
                )
            _require(
                js_entry["scorecard"] == py_scorecard,
                f"Full scorecard mismatch in scenario {s['label']!r}",
            )
            _require(
                js_entry["manifest"] == py_manifest,
                f"Full manifest mismatch in scenario {s['label']!r}",
            )
            if "expect_encoding" in s:
                _require(
                    (js_entry["early_encoding"], js_entry["late_encoding"]) == s["expect_encoding"],
                    f"Encoding mismatch in scenario {s['label']!r}",
                )


def test_html5_textarea_crlf_normalization_preserves_gbk_raw_bytes_and_sha256() -> None:
    """[P0-3] Simulate HTML5 <textarea> CRLF->LF normalization on 48B GBK+CRLF file drop."""
    html = _HTML_PATH.read_text(encoding="utf-8")
    m = re.search(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    _require(m is not None, "Missing inline <script> block in HTML")

    with tempfile.TemporaryDirectory() as raw_tmp:
        tmp_path = Path(raw_tmp)
        early_gbk = tmp_path / "tdx_early_gbk_crlf.csv"
        late_gbk = tmp_path / "tdx_late_gbk_crlf.csv"

        # Exact 48-byte GBK + CRLF reproducer from the WO41 Red-Team Verdict.
        early_bytes = "日期,时间,信号,价格\r\n20260105,09:35,一买,10.00\r\n".encode("gbk")
        late_bytes = (
            "日期,时间,信号,价格\r\n"
            "20260105,09:35,一买,10.00\r\n"
            "20260106,14:00,一卖,11.20\r\n"
        ).encode("gbk")
        _require(len(early_bytes) == 48, f"Expected 48-byte GBK fixture, got {len(early_bytes)}")

        early_gbk.write_bytes(early_bytes)
        late_gbk.write_bytes(late_bytes)

        fixed_salt = "3c" * 32
        py_sum = audit_csv_snapshots(early_gbk, late_gbk, platform="auto")
        py_sc = build_csv_audit_scorecard([py_sum], mode="standard")
        py_mf = build_csv_audit_manifest(py_sc, salt_hex=fixed_salt, mode="standard")

        dom_out = _run_node_json(
            f"""
            import fs from "node:fs";
            import vm from "node:vm";

            const html = fs.readFileSync({json.dumps(str(_HTML_PATH))}, "utf-8");
            const scriptMatch = html.match(/<script>([\\s\\S]*?)<\\/script>/);
            const scriptCode = scriptMatch[1];

            // Build mock DOM where <textarea> strictly enforces WHATWG HTML5 §4.10.11 CRLF->LF value normalization!
            const elements = new Map();
            const demoBtns = [];

            function makeEl(id, tag = "div") {{
              let _val = "";
              const listeners = new Map();
              const classes = new Set();
              const el = {{
                id,
                tagName: tag.toUpperCase(),
                textContent: "",
                innerHTML: "",
                disabled: false,
                style: {{}},
                dataset: {{}},
                files: [],
                classList: {{
                  add: (...c) => c.forEach((x) => classes.add(x)),
                  remove: (...c) => c.forEach((x) => classes.delete(x)),
                  toggle: (c, force) => {{
                    const on = force !== undefined ? Boolean(force) : !classes.has(c);
                    if (on) classes.add(c); else classes.delete(c);
                  }},
                  contains: (c) => classes.has(c),
                }},
                contains: () => false,
                addEventListener: (ev, fn) => {{
                  if (!listeners.has(ev)) listeners.set(ev, []);
                  listeners.get(ev).push(fn);
                }},
                dispatch: async (ev, evtObj = {{}}) => {{
                  const fns = listeners.get(ev) || [];
                  for (const fn of fns) {{
                    await fn({{ preventDefault() {{}}, target: el, ...evtObj }});
                  }}
                }},
                click() {{ return this.dispatch("click"); }},
                select() {{}},
              }};
              if (tag === "textarea") {{
                Object.defineProperty(el, "value", {{
                  get() {{ return _val; }},
                  set(v) {{
                    // Mandatory HTML5 API value normalization: \\r\\n and \\r become \\n!
                    _val = String(v ?? "").replace(/\\r\\n?/g, "\\n");
                  }},
                }});
              }} else {{
                Object.defineProperty(el, "value", {{
                  get() {{ return _val; }},
                  set(v) {{ _val = String(v ?? ""); }},
                }});
              }}
              elements.set(id, el);
              return el;
            }}

            // Extract all IDs from HTML markup
            for (const m of html.matchAll(/<([a-zA-Z0-9]+)\\b[^>]*?\\bid="([^"]+)"[^>]*>/g)) {{
              const tag = m[1].toLowerCase();
              const id = m[2];
              const el = makeEl(id, tag);
              const sampleM = m[0].match(/data-sample="([^"]+)"/);
              if (sampleM) {{
                el.dataset.sample = sampleM[1];
                demoBtns.push(el);
              }}
            }}
            elements.get("priceTolInput").value = "1e-6";
            elements.get("platformSelect").value = "auto";

            let pendingReaders = [];
            class MockFileReader {{
              readAsArrayBuffer(file) {{
                const p = Promise.resolve().then(async () => {{
                  if (this.onload) {{
                    await this.onload({{ target: {{ result: file._buf }} }});
                  }}
                }});
                pendingReaders.push(p);
              }}
            }}

            const sandbox = {{
              console,
              TextEncoder,
              TextDecoder,
              Uint8Array,
              Uint32Array,
              ArrayBuffer,
              DataView,
              Blob,
              URL: {{ createObjectURL: () => "blob:local", revokeObjectURL: () => {{}} }},
              crypto: globalThis.crypto,
              FileReader: MockFileReader,
              navigator: {{ clipboard: {{ writeText: async () => {{}} }} }},
              setTimeout: (fn) => {{ fn(); return 1; }},
              clearTimeout: () => {{}},
              document: {{
                documentElement: {{ lang: "zh-CN" }},
                body: {{ appendChild() {{}}, removeChild() {{}} }},
                getElementById: (id) => {{
                  if (!elements.has(id)) throw new Error("Missing mock element: " + id);
                  return elements.get(id);
                }},
                querySelectorAll: (sel) => sel === ".demo-btn" ? demoBtns : [],
                createElement: (tag) => makeEl("__tmp_" + tag, tag),
                execCommand: () => true,
              }},
            }};
            sandbox.globalThis = sandbox;

            vm.runInNewContext(scriptCode, sandbox);
            await new Promise((r) => setImmediate(r));
            await new Promise((r) => setImmediate(r));

            // Set deterministic custom salt so commitment_sha256 can also be compared bit-for-bit.
            elements.get("saltHexInput").value = {json.dumps(fixed_salt)};

            const earlyBuf = fs.readFileSync({json.dumps(str(early_gbk))});
            const lateBuf = fs.readFileSync({json.dumps(str(late_gbk))});
            const earlyFile = {{
              name: "tdx_early_gbk_crlf.csv",
              _buf: earlyBuf.buffer.slice(earlyBuf.byteOffset, earlyBuf.byteOffset + earlyBuf.byteLength),
            }};
            const lateFile = {{
              name: "tdx_late_gbk_crlf.csv",
              _buf: lateBuf.buffer.slice(lateBuf.byteOffset, lateBuf.byteOffset + lateBuf.byteLength),
            }};

            pendingReaders = [];
            await elements.get("dropEarly").dispatch("drop", {{ dataTransfer: {{ files: [earlyFile] }} }});
            await Promise.all(pendingReaders);
            pendingReaders = [];
            await elements.get("dropLate").dispatch("drop", {{ dataTransfer: {{ files: [lateFile] }} }});
            await Promise.all(pendingReaders);
            await new Promise((r) => setImmediate(r));

            const afterDrop = {{
              textareaHasCr: elements.get("textEarly").value.includes("\\r"),
              hashEarly: elements.get("hashEarly").textContent,
              hashLate: elements.get("hashLate").textContent,
              hashScorecard: elements.get("hashScorecard").textContent,
              hashCommitment: elements.get("hashCommitment").textContent,
              metaEarly: elements.get("metaEarly").innerHTML,
              errorText: elements.get("errorBanner").textContent,
            }};

            // Now simulate real user editing in <textarea> -> must switch from raw GBK bytes to edited UTF-8 text.
            elements.get("textEarly").value = elements.get("textEarly").value.replace("10.00", "10.50");
            await elements.get("textEarly").dispatch("input");
            await elements.get("btnRunAudit").click();
            const afterEditHashEarly = elements.get("hashEarly").textContent;

            // Clear custom salt and run the 3-sample official demo suite button in UI.
            elements.get("saltHexInput").value = "";
            await elements.get("btnDemoSuite").click();
            const suiteUi = {{
              hashScorecard: elements.get("hashScorecard").textContent,
              hashCommitment: elements.get("hashCommitment").textContent,
            }};

            console.log(JSON.stringify({{ afterDrop, afterEditHashEarly, suiteUi }}));
            """
        )

        _require(dom_out["afterDrop"]["errorText"] == "", f"Unexpected UI error: {dom_out['afterDrop']['errorText']}")
        _require(dom_out["afterDrop"]["textareaHasCr"] is False, "Mock textarea did not normalize CRLF to LF")
        _require(
            dom_out["afterDrop"]["hashEarly"] == py_sum.early_csv_sha256,
            f"CRLF tampering detected on early_sha256: UI={dom_out['afterDrop']['hashEarly']} vs PY={py_sum.early_csv_sha256}",
        )
        _require(
            dom_out["afterDrop"]["hashLate"] == py_sum.late_csv_sha256,
            f"CRLF tampering detected on late_sha256: UI={dom_out['afterDrop']['hashLate']} vs PY={py_sum.late_csv_sha256}",
        )
        _require(
            dom_out["afterDrop"]["hashScorecard"] == py_sc["scorecard_sha256"],
            f"UI scorecard_sha256 mismatch: UI={dom_out['afterDrop']['hashScorecard']} vs PY={py_sc['scorecard_sha256']}",
        )
        _require(
            dom_out["afterDrop"]["hashCommitment"] == py_mf["commitment"]["commitment_sha256"],
            f"UI commitment_sha256 mismatch: UI={dom_out['afterDrop']['hashCommitment']} vs PY={py_mf['commitment']['commitment_sha256']}",
        )
        _require("gb18030" in dom_out["afterDrop"]["metaEarly"], "Expected gb18030 encoding chip in metaEarly")
        _require("48 B" in dom_out["afterDrop"]["metaEarly"], "Expected exact 48 B size chip in metaEarly")
        _require(
            dom_out["afterEditHashEarly"] != py_sum.early_csv_sha256,
            "Expected user edit in <textarea> to invalidate cached rawBytes",
        )
        _require(
            dom_out["suiteUi"]["hashScorecard"] == _EXPECTED_SUITE_SCORECARD_SHA256,
            f"UI 3-sample suite scorecard_sha256 mismatch: {dom_out['suiteUi']['hashScorecard']}",
        )
        _require(
            dom_out["suiteUi"]["hashCommitment"] == _EXPECTED_SUITE_COMMITMENT_SHA256,
            f"UI 3-sample suite commitment_sha256 mismatch: {dom_out['suiteUi']['hashCommitment']}",
        )


def test_js_sha256_fallback_canonical_json_and_invalid_date_rejection() -> None:
    core_uri = _CORE_PATH.resolve().as_uri()
    samples = [
        "",
        "hello",
        "缠论防重绘体检",
        "a" * 200,
    ]
    sample_obj = {"z": 1, "a": "缠", "nested": [{"b": -0.0, "c": 1e-6, "a": True}]}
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
    _require(js_out["hashes"] == expected_hashes, "SHA-256 fallback digest mismatch")
    _require(js_out["canon"] == canonical_json_dumps(sample_obj), "Canonical JSON mismatch")
    _require(js_out["badDateRejected"] is True, "Invalid calendar date 2026-02-30 was not rejected")
