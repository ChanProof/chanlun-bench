// Copyright (c) 2026 ChanProof Open Source Contributors
// SPDX-License-Identifier: MIT
// Source: https://github.com/ChanProof/chanlun-bench
//
// Zero-dependency browser & Node.js CSV anti-repaint audit engine.
// Mirrors src/chanlun_bench/csv_audit.py and canonical.py (v0.2.1) with 1:1 deterministic parity.

/* CSV_AUDIT_CORE_BEGIN */
const CSV_AUDIT_SCORECARD_SCHEMA = "chanlun_bench_csv_audit_v1";
const BLIND_COMMIT_DOMAIN = "CHANPROOF_BLIND_COMMIT_V1";
const MANIFEST_SCHEMA = "CHANPROOF_BLIND_COMMIT_V1";
const SALT_BYTE_LENGTH = 32;
const DEMO_SALT_HEX = "00".repeat(31) + "01";

const SUPPORTED_PLATFORMS = Object.freeze(["auto", "tdx", "tradingview", "python"]);
const CANDIDATE_DELIMITERS = Object.freeze([",", "\t", ";"]);
const DEMO_SAMPLE_ORDER = Object.freeze([
  "tdx_zig_repaint_demo",
  "tradingview_pine_lookahead_demo",
  "python_causal_clean_demo",
]);

const TS_ALIASES = Object.freeze([
  "timestamp",
  "ts",
  "datetime",
  "date/time",
  "time",
  "date",
  "dt",
  "bar_time",
  "bar_ts",
  "时间",
  "日期",
  "信号时间",
  "k线时间",
]);
const DATE_PAIR_ALIASES = new Set(["date", "日期"]);
const TIME_PAIR_ALIASES = new Set(["time", "时间"]);

const KIND_ALIASES = Object.freeze([
  "kind",
  "signal",
  "type",
  "action",
  "side",
  "direction",
  "label",
  "信号",
  "类型",
  "方向",
  "买卖点",
  "形态",
]);
const PRICE_ALIASES = Object.freeze([
  "price",
  "signal_price",
  "price usd",
  "close",
  "价格",
  "信号价",
  "收盘价",
]);
const ID_ALIASES = Object.freeze([
  "signal_id",
  "id",
  "sig_id",
  "trade #",
  "信号id",
  "编号",
]);
const CONFIRM_TS_ALIASES = Object.freeze([
  "confirm_ts",
  "birth_ts",
  "confirm_time",
  "确认时间",
  "锁定时间",
]);
const SYMBOL_ALIASES = Object.freeze([
  "symbol",
  "code",
  "ticker",
  "标的",
  "代码",
]);

const DIGITS_ONLY_RE = /^\d+(?:\.\d+)?$/;
// Matches Python float() finite decimal syntax including PEP-515 underscores between digits.
const PY_FLOAT_FINITE_RE =
  /^[+-]?(?:\d(?:_?\d)*(?:\.(?:\d(?:_?\d)*)?)?|\.\d(?:_?\d)*)(?:[eE][+-]?\d(?:_?\d)*)?$/;
const PY_FLOAT_NONFINITE_RE = /^[+-]?(?:inf(?:inity)?|nan)$/i;
const NON_PRINTABLE_RE = /[\p{C}\p{Z}]/u;

const EXPLICIT_DT_PATTERNS = Object.freeze([
  // %Y-%m-%d %H:%M:%S / %H:%M / date-only
  /^(\d{4})-(\d{1,2})-(\d{1,2}) (\d{1,2}):(\d{1,2}):(\d{1,2})$/,
  /^(\d{4})-(\d{1,2})-(\d{1,2}) (\d{1,2}):(\d{1,2})$/,
  /^(\d{4})-(\d{1,2})-(\d{1,2})$/,
  // %Y/%m/%d %H:%M:%S / %H:%M / date-only
  /^(\d{4})\/(\d{1,2})\/(\d{1,2}) (\d{1,2}):(\d{1,2}):(\d{1,2})$/,
  /^(\d{4})\/(\d{1,2})\/(\d{1,2}) (\d{1,2}):(\d{1,2})$/,
  /^(\d{4})\/(\d{1,2})\/(\d{1,2})$/,
  // %Y.%m.%d %H:%M:%S / %H:%M / date-only
  /^(\d{4})\.(\d{1,2})\.(\d{1,2}) (\d{1,2}):(\d{1,2}):(\d{1,2})$/,
  /^(\d{4})\.(\d{1,2})\.(\d{1,2}) (\d{1,2}):(\d{1,2})$/,
  /^(\d{4})\.(\d{1,2})\.(\d{1,2})$/,
  // %Y-%m-%d %H%M / %Y/%m/%d %H%M
  /^(\d{4})-(\d{1,2})-(\d{1,2}) (\d{2})(\d{2})$/,
  /^(\d{4})\/(\d{1,2})\/(\d{1,2}) (\d{2})(\d{2})$/,
  // %Y-%m-%d %H%M%S / %Y/%m/%d %H%M%S
  /^(\d{4})-(\d{1,2})-(\d{1,2}) (\d{2})(\d{2})(\d{2})$/,
  /^(\d{4})\/(\d{1,2})\/(\d{1,2}) (\d{2})(\d{2})(\d{2})$/,
  // %Y%m%d %H:%M:%S / %H:%M / %H%M%S / %H%M
  /^(\d{4})(\d{2})(\d{2}) (\d{1,2}):(\d{1,2}):(\d{1,2})$/,
  /^(\d{4})(\d{2})(\d{2}) (\d{1,2}):(\d{1,2})$/,
  /^(\d{4})(\d{2})(\d{2}) (\d{2})(\d{2})(\d{2})$/,
  /^(\d{4})(\d{2})(\d{2}) (\d{2})(\d{2})$/,
]);

const DEMO_CSV_SAMPLES = Object.freeze({
  tdx_zig_repaint_demo: Object.freeze({
    case_name: "tdx_zig_repaint_demo",
    platform: "tdx",
    early_file: "tdx_zig_repaint_early.csv",
    late_file: "tdx_zig_repaint_late.csv",
    early_csv:
      "日期,时间,代码,信号,价格\n" +
      "2026-01-05,10:00,SYNTH_A01,底分型买入,10.00\n" +
      "2026-01-06,14:00,SYNTH_A01,顶分型卖出,12.00\n" +
      "2026-01-07,10:30,SYNTH_A01,底分型买入,11.00\n" +
      "2026-01-08,15:00,SYNTH_A01,顶分型卖出,12.50\n",
    late_csv:
      "日期,时间,代码,信号,价格\n" +
      "2026-01-05,10:00,SYNTH_A01,底分型买入,10.00\n" +
      "2026-01-06,14:00,SYNTH_A01,顶分型卖出,12.00\n" +
      "2026-01-07,14:30,SYNTH_A01,底分型买入,10.40\n" +
      "2026-01-08,15:00,SYNTH_A01,顶分型卖出,12.50\n" +
      "2026-01-09,14:00,SYNTH_A01,底分型买入,10.80\n",
  }),
  tradingview_pine_lookahead_demo: Object.freeze({
    case_name: "tradingview_pine_lookahead_demo",
    platform: "tradingview",
    early_file: "tradingview_pine_lookahead_early.csv",
    late_file: "tradingview_pine_lookahead_late.csv",
    early_csv:
      "Date/Time,Type,Signal,Price\n" +
      "2026-01-05 10:00,Entry Long,B1,100.00\n" +
      "2026-01-06 11:00,Exit Long,S1,110.00\n" +
      "2026-01-07 10:00,Entry Long,B2,105.00\n" +
      "2026-01-08 14:00,Exit Long,S2,112.00\n",
    late_csv:
      "Date/Time,Type,Signal,Price\n" +
      "2026-01-05 10:00,Entry Long,B1,100.00\n" +
      "2026-01-06 11:00,Exit Long,S1,110.00\n" +
      "2026-01-06 15:00,Entry Long,B1,102.00\n" +
      "2026-01-07 10:00,Exit Short,S1,108.50\n" +
      "2026-01-08 14:00,Exit Long,S2,112.00\n" +
      "2026-01-09 10:00,Entry Long,B1,115.00\n",
  }),
  python_causal_clean_demo: Object.freeze({
    case_name: "python_causal_clean_demo",
    platform: "python",
    early_file: "python_causal_clean_early.csv",
    late_file: "python_causal_clean_late.csv",
    early_csv:
      "timestamp,signal_id,kind,price,confirm_ts\n" +
      "2026-01-05T10:00:00Z,SIG-001,FRACTAL_BOTTOM,50.00,2026-01-05T10:05:00Z\n" +
      "2026-01-06T11:30:00Z,SIG-002,FRACTAL_TOP,58.00,2026-01-06T11:35:00Z\n" +
      "2026-01-07T13:00:00Z,SIG-003,FRACTAL_BOTTOM,54.00,2026-01-07T13:05:00Z\n" +
      "2026-01-08T15:00:00Z,SIG-004,FRACTAL_TOP,60.00,2026-01-08T15:05:00Z\n",
    late_csv:
      "timestamp,signal_id,kind,price,confirm_ts\n" +
      "2026-01-05T10:00:00Z,SIG-001,FRACTAL_BOTTOM,50.00,2026-01-05T10:05:00Z\n" +
      "2026-01-06T11:30:00Z,SIG-002,FRACTAL_TOP,58.00,2026-01-06T11:35:00Z\n" +
      "2026-01-07T13:00:00Z,SIG-003,FRACTAL_BOTTOM,54.00,2026-01-07T13:05:00Z\n" +
      "2026-01-08T15:00:00Z,SIG-004,FRACTAL_TOP,60.00,2026-01-08T15:05:00Z\n" +
      "2026-01-09T10:00:00Z,SIG-005,FRACTAL_BOTTOM,57.00,2026-01-09T10:05:00Z\n" +
      "2026-01-12T14:30:00Z,SIG-006,FRACTAL_TOP,62.00,2026-01-12T14:35:00Z\n",
  }),
});

const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

const _F64_BUF = new ArrayBuffer(8);
const _F64_VIEW = new DataView(_F64_BUF);

function sha256HexFallback(bytes) {
  const len = bytes.length;
  const bitLen = BigInt(len) * 8n;
  const paddedLen = Math.ceil((len + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(bytes);
  padded[len] = 0x80;
  const view = new DataView(padded.buffer);
  view.setUint32(paddedLen - 8, Number((bitLen >> 32n) & 0xffffffffn), false);
  view.setUint32(paddedLen - 4, Number(bitLen & 0xffffffffn), false);

  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const w = new Uint32Array(64);
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));

  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i += 1) {
      w[i] = view.getUint32(offset + i * 4, false);
    }
    for (let i = 16; i < 64; i += 1) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let i = 0; i < 64; i += 1) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }

  return [h0, h1, h2, h3, h4, h5, h6, h7]
    .map((v) => v.toString(16).padStart(8, "0"))
    .join("");
}

async function sha256Hex(inputBytes) {
  const bytes =
    inputBytes instanceof Uint8Array
      ? inputBytes
      : inputBytes instanceof ArrayBuffer
        ? new Uint8Array(inputBytes)
        : new TextEncoder().encode(String(inputBytes));
  if (globalThis.crypto && globalThis.crypto.subtle && typeof globalThis.crypto.subtle.digest === "function") {
    const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
    const arr = new Uint8Array(digest);
    let hex = "";
    for (let i = 0; i < arr.length; i += 1) {
      hex += arr[i].toString(16).padStart(2, "0");
    }
    return hex;
  }
  return sha256HexFallback(bytes);
}

function cmpStr(a, b) {
  if (a === b) return 0;
  let ia = 0;
  let ib = 0;
  while (ia < a.length && ib < b.length) {
    const ca = a.codePointAt(ia);
    const cb = b.codePointAt(ib);
    if (ca !== cb) return ca < cb ? -1 : 1;
    ia += ca > 0xffff ? 2 : 1;
    ib += cb > 0xffff ? 2 : 1;
  }
  return ia < a.length ? 1 : ib < b.length ? -1 : 0;
}

/**
 * Exact IEEE-754 binary64 decomposition and rational half-to-even (banker's) rounding
 * to `decimals` fractional decimal places, matching CPython's `_Py_dg_dtoa` / `round(x, decimals)`.
 */
function roundScaledBigInt(value, decimals = 6) {
  _F64_VIEW.setFloat64(0, value, false);
  const hi = _F64_VIEW.getUint32(0, false);
  const lo = _F64_VIEW.getUint32(4, false);
  const bits = (BigInt(hi) << 32n) | BigInt(lo);
  const signBit = Number((bits >> 63n) & 1n);
  const expBits = Number((bits >> 52n) & 0x7ffn);
  const fracBits = bits & 0xfffffffffffffn;

  if (expBits === 0x7ff) {
    throw new Error(`Cannot round non-finite float: ${String(value)}`);
  }
  if (expBits === 0 && fracBits === 0n) {
    return { signBit, q: 0n };
  }

  let mantissa;
  let binExp;
  if (expBits === 0) {
    mantissa = fracBits;
    binExp = -1074; // 1 - 1023 - 52
  } else {
    mantissa = (1n << 52n) | fracBits;
    binExp = expBits - 1075; // expBits - 1023 - 52
  }

  const p5 = 5n ** BigInt(decimals);
  const shift = binExp + decimals;
  let q;
  if (shift >= 0) {
    q = (mantissa * p5) << BigInt(shift);
  } else {
    const s = BigInt(-shift);
    const num = mantissa * p5;
    q = num >> s;
    const rem = num & ((1n << s) - 1n);
    const half = 1n << (s - 1n);
    if (rem > half || (rem === half && (q & 1n) === 1n)) {
      q += 1n;
    }
  }
  return { signBit, q };
}

function fmtFixed(value, decimals = 6) {
  if (!Number.isFinite(value)) {
    throw new Error(`Cannot format non-finite float: ${String(value)}`);
  }
  const { signBit, q } = roundScaledBigInt(value, decimals);
  const sign = signBit ? "-" : "";
  if (decimals === 0) {
    return sign + q.toString();
  }
  const digits = q.toString().padStart(decimals + 1, "0");
  const cut = digits.length - decimals;
  return `${sign}${digits.slice(0, cut)}.${digits.slice(cut)}`;
}

function fmt6(value) {
  return fmtFixed(value, 6);
}

function roundHalfToEven(value, decimals = 6) {
  if (!Number.isFinite(value)) return value;
  const decStr = fmtFixed(value, decimals);
  const result = Number(decStr);
  return Object.is(result, -0) ? 0 : result;
}

/**
 * Extract shortest round-trip decimal significand digits and base-10 exponent from a finite non-zero JS Number.
 */
function decomposeShortestDecimal(absVal) {
  const absStr = absVal.toString();
  let digits;
  let exp;
  const eIdx = absStr.indexOf("e");
  if (eIdx !== -1) {
    const mant = absStr.slice(0, eIdx);
    exp = Number(absStr.slice(eIdx + 1));
    digits = mant.replace(".", "");
  } else if (absStr.startsWith("0.")) {
    const afterDot = absStr.slice(2);
    let z = 0;
    while (z < afterDot.length && afterDot[z] === "0") z += 1;
    digits = afterDot.slice(z);
    exp = -(z + 1);
  } else {
    const dotIdx = absStr.indexOf(".");
    if (dotIdx === -1) {
      digits = absStr;
      exp = absStr.length - 1;
    } else {
      digits = absStr.slice(0, dotIdx) + absStr.slice(dotIdx + 1);
      exp = dotIdx - 1;
    }
  }
  digits = digits.replace(/0+$/, "") || "0";
  return { digits, exp };
}

/**
 * Exact replica of CPython `float.__repr__` / `json.dumps(float(v))` (including `.0` suffix on whole floats,
 * `-0.0` sign preservation, and two-digit exponent scientific notation for `exp < -4` or `exp >= 16`).
 */
function pythonFloatRepr(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) {
    throw new Error(`Non-finite float is forbidden: ${String(value)}`);
  }
  if (num === 0) {
    return Object.is(num, -0) ? "-0.0" : "0.0";
  }
  const sign = num < 0 ? "-" : "";
  const { digits, exp } = decomposeShortestDecimal(Math.abs(num));
  if (exp < -4 || exp >= 16) {
    const expSign = exp >= 0 ? "+" : "-";
    const expStr = String(Math.abs(exp)).padStart(2, "0");
    if (digits.length === 1) {
      return `${sign}${digits}e${expSign}${expStr}`;
    }
    return `${sign}${digits[0]}.${digits.slice(1)}e${expSign}${expStr}`;
  }
  if (exp < 0) {
    return `${sign}0.${"0".repeat(-exp - 1)}${digits}`;
  }
  if (exp >= digits.length - 1) {
    return `${sign}${digits}${"0".repeat(exp - digits.length + 1)}.0`;
  }
  return `${sign}${digits.slice(0, exp + 1)}.${digits.slice(exp + 1)}`;
}

/**
 * Exact replica of `chanlun_bench.canonical.canonical_json_dumps` number normalization:
 * - Non-finite numbers rejected
 * - `0.0` and `-0.0` serialize as `"0"`
 * - Whole-number floats (`value.is_integer()`) serialize as exact arbitrary-precision integers
 * - Fractional floats use CPython `float.__repr__` (`exp < -4` -> `1e-05` / `1e-06`, `-4 <= exp < 16` -> fixed)
 */
function formatCanonicalNumber(value) {
  if (!Number.isFinite(value)) {
    throw new Error(`Non-finite float is forbidden in canonical JSON: ${String(value)}`);
  }
  if (value === 0) {
    return "0";
  }
  if (Number.isInteger(value)) {
    return BigInt(value).toString();
  }
  return pythonFloatRepr(value);
}

/**
 * Exact replica of CPython `repr(str)` (`!r` formatting) for signal kinds and IDs.
 */
function pyReprStr(input) {
  const s = String(input);
  const quote = s.includes("'") && !s.includes('"') ? '"' : "'";
  let out = quote;
  for (const ch of s) {
    const cp = ch.codePointAt(0);
    if (ch === "\\") {
      out += "\\\\";
    } else if (ch === quote) {
      out += "\\" + quote;
    } else if (cp === 0x09) {
      out += "\\t";
    } else if (cp === 0x0a) {
      out += "\\n";
    } else if (cp === 0x0d) {
      out += "\\r";
    } else if (cp < 0x20 || cp === 0x7f || (cp !== 0x20 && NON_PRINTABLE_RE.test(ch))) {
      if (cp <= 0xff) {
        out += "\\x" + cp.toString(16).padStart(2, "0");
      } else if (cp <= 0xffff) {
        out += "\\u" + cp.toString(16).padStart(4, "0");
      } else {
        out += "\\U" + cp.toString(16).padStart(8, "0");
      }
    } else {
      out += ch;
    }
  }
  out += quote;
  return out;
}

function stripLeadingBom(text) {
  return text.replace(/^\uFEFF+/, "");
}

function normalizeHeader(name) {
  return stripLeadingBom(String(name)).trim().toLowerCase().replace(/\s+/g, " ");
}

function normalizeKind(kind) {
  return String(kind).trim().replace(/\s+/g, " ").toUpperCase();
}

function validateUtcComponents(year, month, day, hour = 0, minute = 0, second = 0) {
  if (year < 1 || year > 9999) return false;
  if (month < 1 || month > 12) return false;
  if (day < 1 || day > 31) return false;
  if (hour < 0 || hour > 23) return false;
  if (minute < 0 || minute > 59) return false;
  if (second < 0 || second > 59) return false;
  const check = new Date(0);
  check.setUTCFullYear(year, month - 1, day);
  check.setUTCHours(hour, minute, second, 0);
  return (
    check.getUTCFullYear() === year &&
    check.getUTCMonth() === month - 1 &&
    check.getUTCDate() === day
  );
}

const MIN_EPOCH_US = -62135596800000000n; // 0001-01-01T00:00:00Z
const MAX_EPOCH_US = 253402300799999999n; // 9999-12-31T23:59:59.999999Z

function componentsToMicros(year, month, day, hour = 0, minute = 0, second = 0, micro = 0, offsetMicros = 0n) {
  if (!validateUtcComponents(year, month, day, hour, minute, second)) {
    throw new Error(`Invalid calendar date/time: ${year}-${month}-${day} ${hour}:${minute}:${second}`);
  }
  const d = new Date(0);
  d.setUTCFullYear(year, month - 1, day);
  d.setUTCHours(hour, minute, second, 0);
  const offUs = typeof offsetMicros === "bigint" ? offsetMicros : BigInt(offsetMicros) * 1000000n;
  const totalUs = BigInt(d.getTime()) * 1000n + BigInt(micro) - offUs;
  if (totalUs < MIN_EPOCH_US || totalUs > MAX_EPOCH_US) {
    throw new Error(`Timestamp out of range [0001..9999]: ${year}-${month}-${day}`);
  }
  return totalUs;
}

function isoWeekToYmd(isoYear, isoWeek, isoWeekday) {
  if (isoYear < 1 || isoYear > 9999 || isoWeek < 1 || isoWeek > 53 || isoWeekday < 1 || isoWeekday > 7) {
    return null;
  }
  const jan4 = new Date(0);
  jan4.setUTCFullYear(isoYear, 0, 4);
  jan4.setUTCHours(0, 0, 0, 0);
  const jan4Dow = jan4.getUTCDay() || 7;
  const w1MonMs = jan4.getTime() - (jan4Dow - 1) * 86400000;
  const targetMs = w1MonMs + ((isoWeek - 1) * 7 + (isoWeekday - 1)) * 86400000;
  const target = new Date(targetMs);
  const targetDow = target.getUTCDay() || 7;
  const thu = new Date(targetMs + (4 - targetDow) * 86400000);
  const checkIsoYear = thu.getUTCFullYear();
  const jan1 = new Date(0);
  jan1.setUTCFullYear(checkIsoYear, 0, 1);
  jan1.setUTCHours(0, 0, 0, 0);
  const checkIsoWeek = Math.floor((thu.getTime() - jan1.getTime()) / 86400000 / 7) + 1;
  const y = target.getUTCFullYear();
  if (checkIsoYear !== isoYear || checkIsoWeek !== isoWeek || y < 1 || y > 9999) {
    return null;
  }
  return {
    year: y,
    month: target.getUTCMonth() + 1,
    day: target.getUTCDate(),
  };
}

/**
 * Mirrors Python 3.11+ `datetime.fromisoformat` (including compact `YYYYMMDDTHHMMSS`,
 * ISO week dates, comma/dot fractional microseconds, and `[+-]HH[:MM[:SS[.ffffff]]]` offsets).
 * Returns `null` when `raw` is not a valid ISO-8601 string so explicit strptime formats can run next.
 */
function tryParseIsoFormatToMicros(raw) {
  const isoCandidate = /[Zz]$/.test(raw) ? `${raw.slice(0, -1)}+00:00` : raw;

  let year;
  let month;
  let day;
  let pos = 0;

  let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoCandidate);
  if (m) {
    year = Number(m[1]);
    month = Number(m[2]);
    day = Number(m[3]);
    pos = 10;
  } else if ((m = /^(\d{4})-W(\d{2})-([1-7])/.exec(isoCandidate))) {
    const ymd = isoWeekToYmd(Number(m[1]), Number(m[2]), Number(m[3]));
    if (!ymd) return null;
    year = ymd.year;
    month = ymd.month;
    day = ymd.day;
    pos = 10;
  } else if ((m = /^(\d{4})W(\d{2})([1-7])/.exec(isoCandidate))) {
    const ymd = isoWeekToYmd(Number(m[1]), Number(m[2]), Number(m[3]));
    if (!ymd) return null;
    year = ymd.year;
    month = ymd.month;
    day = ymd.day;
    pos = 8;
  } else if ((m = /^(\d{4})(\d{2})(\d{2})/.exec(isoCandidate))) {
    year = Number(m[1]);
    month = Number(m[2]);
    day = Number(m[3]);
    pos = 8;
  } else {
    return null;
  }

  if (!validateUtcComponents(year, month, day)) {
    return null;
  }
  if (pos === isoCandidate.length) {
    try {
      return componentsToMicros(year, month, day);
    } catch {
      return null;
    }
  }

  // Python's fromisoformat accepts any single ASCII separator character between date and time.
  const sepCode = isoCandidate.charCodeAt(pos);
  if (sepCode > 0x7f) return null;
  pos += 1;
  if (pos >= isoCandidate.length) return null;

  const rest = isoCandidate.slice(pos);
  const hmMatch = /^(\d{2})/.exec(rest);
  if (!hmMatch) return null;

  const hour = Number(hmMatch[1]);
  let minute = 0;
  let second = 0;
  let tPos = 2;

  if (tPos < rest.length && rest[tPos] === ":") {
    const extMatch = /^:(\d{2})(?::(\d{2}))?/.exec(rest.slice(tPos));
    if (!extMatch) return null;
    minute = Number(extMatch[1]);
    tPos += 3;
    if (extMatch[2] !== undefined) {
      second = Number(extMatch[2]);
      tPos += 3;
    }
  } else if (tPos < rest.length && rest[tPos] >= "0" && rest[tPos] <= "9") {
    const basicMatch = /^(\d{2})(\d{2})?/.exec(rest.slice(tPos));
    if (!basicMatch) return null;
    minute = Number(basicMatch[1]);
    tPos += 2;
    if (basicMatch[2] !== undefined) {
      second = Number(basicMatch[2]);
      tPos += 2;
    }
  }

  let micro = 0;
  if (tPos < rest.length && (rest[tPos] === "." || rest[tPos] === ",")) {
    const fracMatch = /^[.,](\d+)/.exec(rest.slice(tPos));
    if (!fracMatch) return null;
    const frac = fracMatch[1];
    micro = Number(frac.padEnd(6, "0").slice(0, 6));
    tPos += 1 + frac.length;
  }

  let offsetMicros = 0n;
  const tzPart = rest.slice(tPos);
  if (tzPart.length > 0) {
    if (tzPart === "Z" || tzPart === "z") {
      offsetMicros = 0n;
    } else {
      const tzExt = /^([+-])(\d{2})(?::(\d{2})(?::(\d{2})(?:[.,](\d+))?)?)?$/.exec(tzPart);
      const tzBasic = tzExt ? null : /^([+-])(\d{2})(\d{2})(?:(\d{2})(?:[.,](\d+))?)?$/.exec(tzPart);
      const tm = tzExt || tzBasic;
      if (!tm) return null;
      const sign = tm[1] === "+" ? 1n : -1n;
      const offH = Number(tm[2]);
      const offM = tm[3] !== undefined ? Number(tm[3]) : 0;
      const offS = tm[4] !== undefined ? Number(tm[4]) : 0;
      const offMicro = tm[5] !== undefined ? Number(tm[5].padEnd(6, "0").slice(0, 6)) : 0;
      if (offH > 23 || offM > 59 || offS > 59) return null;
      offsetMicros = sign * (BigInt(offH * 3600 + offM * 60 + offS) * 1000000n + BigInt(offMicro));
    }
  }

  try {
    return componentsToMicros(year, month, day, hour, minute, second, micro, offsetMicros);
  } catch {
    return null;
  }
}

function formatUtcIso(epochUs) {
  let sec = epochUs / 1000000n;
  let remUs = epochUs % 1000000n;
  if (remUs < 0n) {
    remUs += 1000000n;
    sec -= 1n;
  }
  const d = new Date(Number(sec) * 1000);
  const year = String(d.getUTCFullYear()).padStart(4, "0");
  const month = String(d.getUTCMonth() + 1).padStart(2, "0");
  const day = String(d.getUTCDate()).padStart(2, "0");
  const hour = String(d.getUTCHours()).padStart(2, "0");
  const minute = String(d.getUTCMinutes()).padStart(2, "0");
  const second = String(d.getUTCSeconds()).padStart(2, "0");
  if (remUs === 0n) {
    return `${year}-${month}-${day}T${hour}:${minute}:${second}Z`;
  }
  const microStr = String(remUs).padStart(6, "0");
  return `${year}-${month}-${day}T${hour}:${minute}:${second}.${microStr}Z`;
}

function parseTimestampToMicros(value) {
  const raw = String(value).trim().replace(/\s+/g, " ");
  if (!raw) {
    throw new Error("Empty timestamp value.");
  }

  if (DIGITS_ONLY_RE.test(raw)) {
    const hasDot = raw.includes(".");
    if (!hasDot && raw.length === 8) {
      const y = Number(raw.slice(0, 4));
      const m = Number(raw.slice(4, 6));
      const d = Number(raw.slice(6, 8));
      try {
        return componentsToMicros(y, m, d);
      } catch {
        throw new Error(`Invalid YYYYMMDD timestamp: ${JSON.stringify(value)}`);
      }
    }
    if (!hasDot && raw.length === 12) {
      const y = Number(raw.slice(0, 4));
      const m = Number(raw.slice(4, 6));
      const d = Number(raw.slice(6, 8));
      const hh = Number(raw.slice(8, 10));
      const mm = Number(raw.slice(10, 12));
      try {
        return componentsToMicros(y, m, d, hh, mm);
      } catch {
        throw new Error(`Invalid YYYYMMDDHHMM timestamp: ${JSON.stringify(value)}`);
      }
    }
    if (!hasDot && raw.length === 14) {
      const y = Number(raw.slice(0, 4));
      const m = Number(raw.slice(4, 6));
      const d = Number(raw.slice(6, 8));
      const hh = Number(raw.slice(8, 10));
      const mm = Number(raw.slice(10, 12));
      const ss = Number(raw.slice(12, 14));
      try {
        return componentsToMicros(y, m, d, hh, mm, ss);
      } catch {
        throw new Error(`Invalid YYYYMMDDHHMMSS timestamp: ${JSON.stringify(value)}`);
      }
    }

    const epochNum = Number(raw);
    if (!Number.isFinite(epochNum)) {
      throw new Error(`Non-finite epoch timestamp: ${JSON.stringify(value)}`);
    }
    const isMs = Math.abs(epochNum) >= 1e12;
    let micros;
    if (!hasDot) {
      micros = isMs ? BigInt(raw) * 1000n : BigInt(raw) * 1000000n;
    } else {
      const epochSec = isMs ? epochNum / 1000.0 : epochNum;
      if (!Number.isFinite(epochSec)) {
        throw new Error(`Out-of-range epoch timestamp: ${JSON.stringify(value)}`);
      }
      const { signBit, q } = roundScaledBigInt(epochSec, 6);
      micros = signBit ? -q : q;
    }
    if (micros < MIN_EPOCH_US || micros > MAX_EPOCH_US) {
      throw new Error(`Out-of-range epoch timestamp: ${JSON.stringify(value)}`);
    }
    return micros;
  }

  const isoMicros = tryParseIsoFormatToMicros(raw);
  if (isoMicros !== null) {
    return isoMicros;
  }

  for (let i = 0; i < EXPLICIT_DT_PATTERNS.length; i += 1) {
    const m = EXPLICIT_DT_PATTERNS[i].exec(raw);
    if (!m) continue;
    const year = Number(m[1]);
    const month = Number(m[2]);
    const day = Number(m[3]);
    const hour = m[4] ? Number(m[4]) : 0;
    const minute = m[5] ? Number(m[5]) : 0;
    const second = m[6] ? Number(m[6]) : 0;
    try {
      return componentsToMicros(year, month, day, hour, minute, second);
    } catch {
      continue;
    }
  }

  throw new Error(
    `Unparseable timestamp ${JSON.stringify(value)}. Supported formats include ISO-8601, ` +
      "YYYY/MM/DD HH:MM, YYYY-MM-DD HH:MM:SS, YYYYMMDD, and UNIX epoch seconds/ms."
  );
}

function decodeCsvBytes(rawBytes, sourceLabel) {
  const bytes =
    rawBytes instanceof Uint8Array
      ? rawBytes
      : rawBytes instanceof ArrayBuffer
        ? new Uint8Array(rawBytes)
        : new TextEncoder().encode(String(rawBytes));
  if (bytes.length === 0) {
    throw new Error(`CSV file is empty: ${sourceLabel}`);
  }

  const hasUtf8Bom =
    bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf;
  const attempts = [
    { label: hasUtf8Bom ? "utf-8-sig" : "utf-8", decoderName: "utf-8", stripBom: true },
    { label: "gb18030", decoderName: "gb18030", stripBom: false },
    { label: "gbk", decoderName: "gbk", stripBom: false },
  ];

  for (let i = 0; i < attempts.length; i += 1) {
    const item = attempts[i];
    try {
      const decoder = new TextDecoder(item.decoderName, { fatal: true, ignoreBOM: true });
      let text = decoder.decode(bytes);
      if (item.stripBom && text.charCodeAt(0) === 0xfeff) {
        text = text.slice(1);
      }
      if (!text.trim()) {
        throw new Error(`CSV file is empty: ${sourceLabel}`);
      }
      return { text, encoding: item.label };
    } catch (err) {
      if (err && typeof err.message === "string" && err.message.startsWith("CSV file is empty:")) {
        throw err;
      }
    }
  }

  throw new Error(
    `Failed to decode CSV file ${sourceLabel} using encodings ('utf-8-sig', 'utf-8', 'gb18030', 'gbk').`
  );
}

function parseCsvRecords(text, delimiter) {
  const records = [];
  let row = [];
  let field = "";
  let inQuotes = false;
  let fieldStarted = false;
  let i = 0;
  const len = text.length;

  while (i < len) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (i + 1 < len && text[i + 1] === '"') {
          field += '"';
          i += 2;
          continue;
        }
        inQuotes = false;
        i += 1;
        continue;
      }
      field += ch;
      i += 1;
      continue;
    }

    if (ch === '"' && !fieldStarted) {
      inQuotes = true;
      fieldStarted = true;
      i += 1;
      continue;
    }
    if (ch === delimiter) {
      row.push(field);
      field = "";
      fieldStarted = false;
      i += 1;
      continue;
    }
    if (ch === "\r" || ch === "\n") {
      row.push(field);
      if (row.length === 1 && row[0] === "" && !fieldStarted) {
        records.push([]);
      } else {
        records.push(row);
      }
      row = [];
      field = "";
      fieldStarted = false;
      if (ch === "\r" && i + 1 < len && text[i + 1] === "\n") {
        i += 2;
      } else {
        i += 1;
      }
      continue;
    }
    field += ch;
    fieldStarted = true;
    i += 1;
  }

  if (fieldStarted || row.length > 0) {
    row.push(field);
    records.push(row);
  }
  return records;
}

function detectDelimiter(text) {
  const sampleLines = text
    .split(/\r\n|\n|\r/)
    .filter((line) => line.trim().length > 0)
    .slice(0, 5);
  if (sampleLines.length === 0) {
    throw new Error("CSV file contains no non-empty lines.");
  }
  const header = sampleLines[0];
  let bestDelim = ",";
  let bestScore0 = -1;
  let bestScore1 = -1;

  for (let i = 0; i < CANDIDATE_DELIMITERS.length; i += 1) {
    const delim = CANDIDATE_DELIMITERS[i];
    const cols = sampleLines.map((line) => {
      const parsed = parseCsvRecords(line, delim);
      return parsed.length > 0 ? parsed[0].length : 0;
    });
    const headerCols = cols[0];
    if (headerCols < 2) continue;
    const consistent = new Set(cols).size === 1 ? 1 : 0;
    if (consistent > bestScore0 || (consistent === bestScore0 && headerCols > bestScore1)) {
      bestScore0 = consistent;
      bestScore1 = headerCols;
      bestDelim = delim;
    }
  }

  if (bestScore1 < 2) {
    throw new Error(
      `Could not detect a valid CSV delimiter (',', tab, or ';') from header line: ${JSON.stringify(header)}`
    );
  }
  return bestDelim;
}

function validatePlatform(platform) {
  const normalized = String(platform || "auto").trim().toLowerCase();
  if (!SUPPORTED_PLATFORMS.includes(normalized)) {
    throw new Error(
      `Unsupported platform ${JSON.stringify(platform)}. Expected one of ${JSON.stringify(SUPPORTED_PLATFORMS)}.`
    );
  }
  return normalized;
}

function resolveHeaderIndex(normHeaders, rawHeaders, aliases, override, fieldName, required, sourceLabel) {
  if (override !== null && override !== undefined && String(override).trim() !== "") {
    const target = normalizeHeader(override);
    const idx = normHeaders.indexOf(target);
    if (idx === -1) {
      throw new Error(
        `Column override ${JSON.stringify(override)} for '${fieldName}' not found in ${sourceLabel}. ` +
          `Available headers: ${JSON.stringify(rawHeaders)}`
      );
    }
    return idx;
  }
  for (let i = 0; i < aliases.length; i += 1) {
    const idx = normHeaders.indexOf(aliases[i]);
    if (idx !== -1) return idx;
  }
  if (required) {
    throw new Error(
      `Missing required '${fieldName}' column in ${sourceLabel}. ` +
        `Found headers: ${JSON.stringify(rawHeaders)}. Expected one of ${JSON.stringify(aliases)} ` +
        "or specify an explicit column override."
    );
  }
  return null;
}

function detectPlatformLabel(normHeaders, requested) {
  if (requested !== "auto") return requested;
  const headerSet = new Set(normHeaders);
  if (["日期", "信号", "价格", "买卖点", "信号价"].some((h) => headerSet.has(h))) {
    return "tdx";
  }
  if (["date/time", "price usd", "trade #"].some((h) => headerSet.has(h))) {
    return "tradingview";
  }
  if (["signal_id", "confirm_ts", "birth_ts"].some((h) => headerSet.has(h))) {
    return "python";
  }
  return "auto";
}

function parsePrice(rawValue, rowNumber, sourceLabel) {
  const cleaned = String(rawValue).trim().replace(/,/g, "");
  if (!cleaned) {
    throw new Error(`Empty price at row ${rowNumber} in ${sourceLabel}.`);
  }
  if (PY_FLOAT_NONFINITE_RE.test(cleaned)) {
    throw new Error(
      `Non-finite price ${pyReprStr(rawValue)} at row ${rowNumber} in ${sourceLabel}.`
    );
  }
  if (!PY_FLOAT_FINITE_RE.test(cleaned)) {
    throw new Error(
      `Invalid numeric price ${pyReprStr(rawValue)} at row ${rowNumber} in ${sourceLabel}.`
    );
  }
  const price = Number(cleaned.replace(/_/g, ""));
  if (!Number.isFinite(price)) {
    throw new Error(
      `Non-finite price ${pyReprStr(rawValue)} at row ${rowNumber} in ${sourceLabel}.`
    );
  }
  return price;
}

function parseCsvSignalsFromText(text, sourceLabel = "input.csv", options = {}) {
  const requestedPlatform = validatePlatform(options.platform || "auto");
  if (!text || !text.trim()) {
    throw new Error(`CSV file is empty: ${sourceLabel}`);
  }
  const delimiter = detectDelimiter(text);
  const records = parseCsvRecords(text, delimiter);

  let rawHeaders = null;
  let headerRowIndex = -1;
  let headerRowNumber = 0;
  for (let i = 0; i < records.length; i += 1) {
    const rec = records[i];
    if (!rec || rec.length === 0 || !rec.some((cell) => cell.trim() !== "")) {
      continue;
    }
    rawHeaders = rec.map((cell) => stripLeadingBom(cell).trim());
    headerRowIndex = i;
    headerRowNumber = i + 1;
    break;
  }

  if (!rawHeaders) {
    throw new Error(`CSV file ${sourceLabel} contains no header row.`);
  }

  const normHeaders = rawHeaders.map(normalizeHeader);
  const detectedPlatform = detectPlatformLabel(normHeaders, requestedPlatform);

  const tsOverride =
    options.ts_col !== undefined && options.ts_col !== null && String(options.ts_col).trim() !== ""
      ? options.ts_col
      : null;

  let datePairIdx = null;
  let timePairIdx = null;
  let tsIdx = null;
  if (tsOverride === null) {
    const dateCandidates = [];
    const timeCandidates = [];
    for (let i = 0; i < normHeaders.length; i += 1) {
      if (DATE_PAIR_ALIASES.has(normHeaders[i])) dateCandidates.push(i);
      if (TIME_PAIR_ALIASES.has(normHeaders[i])) timeCandidates.push(i);
    }
    if (dateCandidates.length > 0 && timeCandidates.length > 0) {
      datePairIdx = dateCandidates[0];
      timePairIdx = timeCandidates[0];
    } else {
      tsIdx = resolveHeaderIndex(normHeaders, rawHeaders, TS_ALIASES, null, "timestamp", true, sourceLabel);
    }
  } else {
    tsIdx = resolveHeaderIndex(
      normHeaders,
      rawHeaders,
      TS_ALIASES,
      tsOverride,
      "timestamp",
      true,
      sourceLabel
    );
  }

  const kindIdx = resolveHeaderIndex(
    normHeaders,
    rawHeaders,
    KIND_ALIASES,
    options.kind_col,
    "kind",
    true,
    sourceLabel
  );
  const priceIdx = resolveHeaderIndex(
    normHeaders,
    rawHeaders,
    PRICE_ALIASES,
    options.price_col,
    "price",
    true,
    sourceLabel
  );
  const idIdx = resolveHeaderIndex(
    normHeaders,
    rawHeaders,
    ID_ALIASES,
    options.id_col,
    "signal_id",
    false,
    sourceLabel
  );
  const confirmIdx = resolveHeaderIndex(
    normHeaders,
    rawHeaders,
    CONFIRM_TS_ALIASES,
    options.confirm_ts_col,
    "confirm_ts",
    false,
    sourceLabel
  );
  const symbolIdx = resolveHeaderIndex(
    normHeaders,
    rawHeaders,
    SYMBOL_ALIASES,
    null,
    "symbol",
    false,
    sourceLabel
  );

  const rows = [];
  for (let i = headerRowIndex + 1; i < records.length; i += 1) {
    const rec = records[i];
    const rowNumber = headerRowNumber + (i - headerRowIndex);
    if (!rec || rec.length === 0 || !rec.some((cell) => cell.trim() !== "")) {
      continue;
    }
    if (rec.length < rawHeaders.length) {
      throw new Error(
        `Malformed CSV row ${rowNumber} in ${sourceLabel}: expected at least ` +
          `${rawHeaders.length} columns, got ${rec.length}.`
      );
    }

    const rawTs =
      datePairIdx !== null && timePairIdx !== null
        ? `${rec[datePairIdx].trim()} ${rec[timePairIdx].trim()}`.trim()
        : rec[tsIdx].trim();

    let tsUs;
    try {
      tsUs = parseTimestampToMicros(rawTs);
    } catch (err) {
      throw new Error(`Row ${rowNumber} in ${sourceLabel}: ${err.message}`);
    }
    const normTs = formatUtcIso(tsUs);

    const kind = rec[kindIdx].trim();
    if (!kind) {
      throw new Error(`Empty signal/kind at row ${rowNumber} in ${sourceLabel}.`);
    }

    const price = parsePrice(rec[priceIdx], rowNumber, sourceLabel);
    const signalId = idIdx !== null ? rec[idIdx].trim() || null : null;
    const symbol = symbolIdx !== null ? rec[symbolIdx].trim() || null : null;

    let confirmTs = null;
    if (confirmIdx !== null) {
      const rawConfirm = rec[confirmIdx].trim();
      if (rawConfirm) {
        let confirmUs;
        try {
          confirmUs = parseTimestampToMicros(rawConfirm);
        } catch (err) {
          throw new Error(`Row ${rowNumber} confirm_ts in ${sourceLabel}: ${err.message}`);
        }
        confirmTs = formatUtcIso(confirmUs);
      }
    }

    rows.push({
      ts: normTs,
      kind,
      price,
      row_number: rowNumber,
      signal_id: signalId,
      confirm_ts: confirmTs,
      symbol,
      raw_ts: rawTs,
    });
  }

  return {
    rows,
    detected_platform: detectedPlatform,
    delimiter,
    raw_headers: rawHeaders,
  };
}

async function parseCsvSignalsFromBytes(rawBytes, sourceLabel = "input.csv", options = {}) {
  const bytes =
    rawBytes instanceof Uint8Array
      ? rawBytes
      : rawBytes instanceof ArrayBuffer
        ? new Uint8Array(rawBytes)
        : new TextEncoder().encode(String(rawBytes));
  const sha = await sha256Hex(bytes);
  const decoded = decodeCsvBytes(bytes, sourceLabel);
  const parsed = parseCsvSignalsFromText(decoded.text, sourceLabel, options);
  return {
    rows: parsed.rows,
    csv_sha256: sha,
    detected_platform: parsed.detected_platform,
    encoding: decoded.encoding,
    delimiter: parsed.delimiter,
    raw_headers: parsed.raw_headers,
    byte_length: bytes.length,
    decoded_text: decoded.text,
  };
}

function compareRows(a, b) {
  const ta = parseTimestampToMicros(a.ts);
  const tb = parseTimestampToMicros(b.ts);
  if (ta !== tb) return ta < tb ? -1 : 1;
  const sc = cmpStr(a.symbol || "", b.symbol || "");
  if (sc !== 0) return sc;
  const kc = cmpStr(normalizeKind(a.kind), normalizeKind(b.kind));
  if (kc !== 0) return kc;
  if (a.price !== b.price) return a.price < b.price ? -1 : 1;
  return a.row_number - b.row_number;
}

function isPriceClose(a, b, priceTol) {
  return Math.abs(a - b) <= priceTol;
}

function matchBySymbolTs(earlyRows, lateRows, priceTol, defects) {
  const earlyGroups = new Map();
  const lateGroups = new Map();

  for (let i = 0; i < earlyRows.length; i += 1) {
    const r = earlyRows[i];
    const key = JSON.stringify([r.symbol || "", r.ts]);
    if (!earlyGroups.has(key)) earlyGroups.set(key, []);
    earlyGroups.get(key).push(r);
  }
  for (let i = 0; i < lateRows.length; i += 1) {
    const r = lateRows[i];
    const key = JSON.stringify([r.symbol || "", r.ts]);
    if (!lateGroups.has(key)) lateGroups.set(key, []);
    lateGroups.get(key).push(r);
  }

  const allKeys = Array.from(new Set([...earlyGroups.keys(), ...lateGroups.keys()])).map((k) => {
    const [sym, ts] = JSON.parse(k);
    return { key: k, sym, ts, tsUs: parseTimestampToMicros(ts) };
  });
  allKeys.sort((a, b) => {
    if (a.tsUs !== b.tsUs) return a.tsUs < b.tsUs ? -1 : 1;
    return cmpStr(a.sym, b.sym);
  });

  let unchanged = 0;
  let disappeared = 0;
  let backfilled = 0;
  let mutated = 0;

  for (let k = 0; k < allKeys.length; k += 1) {
    const { key, sym, ts } = allKeys[k];
    const eList = (earlyGroups.get(key) || []).slice().sort(compareRows);
    const lList = (lateGroups.get(key) || []).slice().sort(compareRows);
    const lUsed = new Array(lList.length).fill(false);
    const eUnmatched = [];

    for (let i = 0; i < eList.length; i += 1) {
      const eRow = eList[i];
      const eKindNorm = normalizeKind(eRow.kind);
      let matchedIdx = -1;
      for (let j = 0; j < lList.length; j += 1) {
        if (lUsed[j]) continue;
        if (normalizeKind(lList[j].kind) === eKindNorm && isPriceClose(eRow.price, lList[j].price, priceTol)) {
          matchedIdx = j;
          break;
        }
      }
      if (matchedIdx !== -1) {
        lUsed[matchedIdx] = true;
        unchanged += 1;
      } else {
        eUnmatched.push(eRow);
      }
    }

    const lUnmatched = [];
    for (let j = 0; j < lList.length; j += 1) {
      if (!lUsed[j]) lUnmatched.push(lList[j]);
    }

    const pairCount = Math.min(eUnmatched.length, lUnmatched.length);
    for (let i = 0; i < pairCount; i += 1) {
      const eRow = eUnmatched[i];
      const lRow = lUnmatched[i];
      mutated += 1;
      const changes = [];
      if (normalizeKind(eRow.kind) !== normalizeKind(lRow.kind)) {
        changes.push(`kind ${pyReprStr(eRow.kind)} -> ${pyReprStr(lRow.kind)}`);
      }
      if (!isPriceClose(eRow.price, lRow.price, priceTol)) {
        changes.push(`price ${fmt6(eRow.price)} -> ${fmt6(lRow.price)}`);
      }
      defects.push({
        defect_type: "mutated_signal",
        ts,
        signal_id: eRow.signal_id || lRow.signal_id,
        symbol: sym || null,
        early_kind: eRow.kind,
        late_kind: lRow.kind,
        early_price: roundHalfToEven(eRow.price, 6),
        late_price: roundHalfToEven(lRow.price, 6),
        details: "Signal mutated at same timestamp: " + changes.join("; "),
      });
    }

    for (let i = pairCount; i < eUnmatched.length; i += 1) {
      const eRow = eUnmatched[i];
      disappeared += 1;
      defects.push({
        defect_type: "disappeared_signal",
        ts: eRow.ts,
        signal_id: eRow.signal_id,
        symbol: eRow.symbol,
        early_kind: eRow.kind,
        late_kind: null,
        early_price: roundHalfToEven(eRow.price, 6),
        late_price: null,
        details: `Signal present in early snapshot disappeared in late snapshot (${eRow.kind} @ ${fmt6(eRow.price)}).`,
      });
    }

    for (let i = pairCount; i < lUnmatched.length; i += 1) {
      const lRow = lUnmatched[i];
      backfilled += 1;
      defects.push({
        defect_type: "backfilled_signal",
        ts: lRow.ts,
        signal_id: lRow.signal_id,
        symbol: lRow.symbol,
        early_kind: null,
        late_kind: lRow.kind,
        early_price: null,
        late_price: roundHalfToEven(lRow.price, 6),
        details: `Historical signal retroactively appeared inside cutoff window (${lRow.kind} @ ${fmt6(lRow.price)}).`,
      });
    }
  }

  return { unchanged, disappeared, backfilled, mutated };
}

function auditCsvRows(earlyRows, lateRows, options = {}) {
  const resolvedPlatform = validatePlatform(options.platform || "auto");
  const priceTol = options.price_tol !== undefined && options.price_tol !== null ? Number(options.price_tol) : 1e-6;
  if (priceTol < 0 || !Number.isFinite(priceTol)) {
    throw new Error(`price_tol must be a finite non-negative float, got ${JSON.stringify(options.price_tol)}.`);
  }

  let cutoffUs = null;
  if (options.cutoff_ts !== undefined && options.cutoff_ts !== null && String(options.cutoff_ts).trim() !== "") {
    cutoffUs = parseTimestampToMicros(options.cutoff_ts);
  } else if (earlyRows.length > 0) {
    cutoffUs = parseTimestampToMicros(earlyRows[0].ts);
    for (let i = 1; i < earlyRows.length; i += 1) {
      const cur = parseTimestampToMicros(earlyRows[i].ts);
      if (cur > cutoffUs) cutoffUs = cur;
    }
  }
  const cutoffIso = cutoffUs !== null ? formatUtcIso(cutoffUs) : null;

  let earlyWindow = [];
  let lateWindow = [];
  let newPostCutoffSignals = 0;
  if (cutoffUs !== null) {
    earlyWindow = earlyRows.filter((r) => parseTimestampToMicros(r.ts) <= cutoffUs);
    lateWindow = lateRows.filter((r) => parseTimestampToMicros(r.ts) <= cutoffUs);
    for (let i = 0; i < lateRows.length; i += 1) {
      if (parseTimestampToMicros(lateRows[i].ts) > cutoffUs) {
        newPostCutoffSignals += 1;
      }
    }
  }

  const defects = [];

  // Causal order check: confirm_ts < ts is impossible without look-ahead.
  let causalOrderViolations = 0;
  const seenCausalKeys = new Set();
  const combinedWindow = earlyWindow.concat(lateWindow);
  for (let i = 0; i < combinedWindow.length; i += 1) {
    const row = combinedWindow[i];
    if (row.confirm_ts === null || row.confirm_ts === undefined) continue;
    if (parseTimestampToMicros(row.confirm_ts) < parseTimestampToMicros(row.ts)) {
      const dedupKey = JSON.stringify([
        row.symbol || "",
        row.signal_id || "",
        row.ts,
        row.confirm_ts,
        normalizeKind(row.kind),
        roundHalfToEven(row.price, 6),
      ]);
      if (seenCausalKeys.has(dedupKey)) continue;
      seenCausalKeys.add(dedupKey);
      causalOrderViolations += 1;
      defects.push({
        defect_type: "causal_order_violation",
        ts: row.ts,
        signal_id: row.signal_id,
        symbol: row.symbol,
        early_kind: row.kind,
        late_kind: row.kind,
        early_price: roundHalfToEven(row.price, 6),
        late_price: roundHalfToEven(row.price, 6),
        details: `confirm_ts (${row.confirm_ts}) precedes signal timestamp (${row.ts}).`,
      });
    }
  }

  let unchanged = 0;
  let disappeared = 0;
  let backfilled = 0;
  let shifted = 0;
  let mutated = 0;

  const useSignalId =
    earlyWindow.some((r) => Boolean(r.signal_id)) || lateWindow.some((r) => Boolean(r.signal_id));

  if (useSignalId) {
    const earlyWithId = earlyWindow.filter((r) => Boolean(r.signal_id));
    const lateWithId = lateWindow.filter((r) => Boolean(r.signal_id));
    const earlyWithoutId = earlyWindow.filter((r) => !r.signal_id);
    const lateWithoutId = lateWindow.filter((r) => !r.signal_id);

    const eById = new Map();
    const lById = new Map();
    for (let i = 0; i < earlyWithId.length; i += 1) {
      const r = earlyWithId[i];
      const key = JSON.stringify([r.symbol || "", r.signal_id || ""]);
      if (!eById.has(key)) eById.set(key, []);
      eById.get(key).push(r);
    }
    for (let i = 0; i < lateWithId.length; i += 1) {
      const r = lateWithId[i];
      const key = JSON.stringify([r.symbol || "", r.signal_id || ""]);
      if (!lById.has(key)) lById.set(key, []);
      lById.get(key).push(r);
    }

    const idKeys = Array.from(new Set([...eById.keys(), ...lById.keys()])).map((k) => {
      const [sym, sigId] = JSON.parse(k);
      return { key: k, sym, sigId };
    });
    idKeys.sort((a, b) => {
      const sc = cmpStr(a.sym, b.sym);
      if (sc !== 0) return sc;
      return cmpStr(a.sigId, b.sigId);
    });

    for (let k = 0; k < idKeys.length; k += 1) {
      const { key, sym, sigId } = idKeys[k];
      const eList = (eById.get(key) || []).slice().sort(compareRows);
      const lList = (lById.get(key) || []).slice().sort(compareRows);
      const pairCount = Math.min(eList.length, lList.length);

      for (let i = 0; i < pairCount; i += 1) {
        const eRow = eList[i];
        const lRow = lList[i];
        const sameTs = parseTimestampToMicros(eRow.ts) === parseTimestampToMicros(lRow.ts);
        const sameKind = normalizeKind(eRow.kind) === normalizeKind(lRow.kind);
        const samePrice = isPriceClose(eRow.price, lRow.price, priceTol);
        if (sameTs && sameKind && samePrice) {
          unchanged += 1;
        } else if (!sameTs) {
          shifted += 1;
          const notes = [`ts ${eRow.ts} -> ${lRow.ts}`];
          if (!sameKind) notes.push(`kind ${pyReprStr(eRow.kind)} -> ${pyReprStr(lRow.kind)}`);
          if (!samePrice) notes.push(`price ${fmt6(eRow.price)} -> ${fmt6(lRow.price)}`);
          defects.push({
            defect_type: "timestamp_shift",
            ts: eRow.ts,
            signal_id: sigId,
            symbol: sym || null,
            early_kind: eRow.kind,
            late_kind: lRow.kind,
            early_price: roundHalfToEven(eRow.price, 6),
            late_price: roundHalfToEven(lRow.price, 6),
            details: "Signal shifted across timestamps: " + notes.join("; "),
          });
        } else {
          mutated += 1;
          const notes = [];
          if (!sameKind) notes.push(`kind ${pyReprStr(eRow.kind)} -> ${pyReprStr(lRow.kind)}`);
          if (!samePrice) notes.push(`price ${fmt6(eRow.price)} -> ${fmt6(lRow.price)}`);
          defects.push({
            defect_type: "mutated_signal",
            ts: eRow.ts,
            signal_id: sigId,
            symbol: sym || null,
            early_kind: eRow.kind,
            late_kind: lRow.kind,
            early_price: roundHalfToEven(eRow.price, 6),
            late_price: roundHalfToEven(lRow.price, 6),
            details: "Signal mutated at same timestamp: " + notes.join("; "),
          });
        }
      }

      for (let i = pairCount; i < eList.length; i += 1) {
        const eRow = eList[i];
        disappeared += 1;
        defects.push({
          defect_type: "disappeared_signal",
          ts: eRow.ts,
          signal_id: sigId,
          symbol: sym || null,
          early_kind: eRow.kind,
          late_kind: null,
          early_price: roundHalfToEven(eRow.price, 6),
          late_price: null,
          details: `Signal ${pyReprStr(sigId)} present in early snapshot disappeared in late snapshot.`,
        });
      }

      for (let i = pairCount; i < lList.length; i += 1) {
        const lRow = lList[i];
        backfilled += 1;
        defects.push({
          defect_type: "backfilled_signal",
          ts: lRow.ts,
          signal_id: sigId,
          symbol: sym || null,
          early_kind: null,
          late_kind: lRow.kind,
          early_price: null,
          late_price: roundHalfToEven(lRow.price, 6),
          details: `Signal ${pyReprStr(sigId)} retroactively appeared inside cutoff window.`,
        });
      }
    }

    if (earlyWithoutId.length > 0 || lateWithoutId.length > 0) {
      const rest = matchBySymbolTs(earlyWithoutId, lateWithoutId, priceTol, defects);
      unchanged += rest.unchanged;
      disappeared += rest.disappeared;
      backfilled += rest.backfilled;
      mutated += rest.mutated;
    }
  } else {
    const res = matchBySymbolTs(earlyWindow, lateWindow, priceTol, defects);
    unchanged = res.unchanged;
    disappeared = res.disappeared;
    backfilled = res.backfilled;
    mutated = res.mutated;
  }

  defects.sort((a, b) => {
    const ta = parseTimestampToMicros(a.ts);
    const tb = parseTimestampToMicros(b.ts);
    if (ta !== tb) return ta < tb ? -1 : 1;
    let c = cmpStr(a.defect_type, b.defect_type);
    if (c !== 0) return c;
    c = cmpStr(a.symbol || "", b.symbol || "");
    if (c !== 0) return c;
    c = cmpStr(a.signal_id || "", b.signal_id || "");
    if (c !== 0) return c;
    c = cmpStr(a.early_kind || "", b.early_kind || "");
    if (c !== 0) return c;
    return cmpStr(a.late_kind || "", b.late_kind || "");
  });

  const totalEarly = earlyWindow.length;
  const totalLate = lateWindow.length;
  const disappearedRate = totalEarly > 0 ? disappeared / totalEarly : 0.0;
  const shiftRate = totalEarly > 0 ? shifted / totalEarly : 0.0;
  const mutationRate = totalEarly > 0 ? mutated / totalEarly : 0.0;
  const backfillRate = totalLate > 0 ? backfilled / totalLate : 0.0;

  const defectTotal = disappeared + backfilled + shifted + mutated + causalOrderViolations;
  let overallRepaintRate = 0.0;
  if (!(totalEarly === 0 && totalLate === 0)) {
    const eventDenom = Math.max(totalEarly + backfilled, totalLate, 1);
    overallRepaintRate = Math.min(1.0, defectTotal / eventDenom);
  }

  let status;
  let passed;
  if (totalEarly === 0) {
    status = "EMPTY_WINDOW";
    passed = false;
  } else if (defectTotal === 0) {
    status = "PASS";
    passed = true;
  } else {
    status = "REPAINT_DETECTED";
    passed = false;
  }

  return {
    case_name: options.case_name || "csv_audit",
    platform: resolvedPlatform,
    early_file: options.early_file || "early.csv",
    late_file: options.late_file || "late.csv",
    early_csv_sha256: options.early_csv_sha256 || "",
    late_csv_sha256: options.late_csv_sha256 || "",
    cutoff_ts: cutoffIso,
    price_tol: priceTol,
    total_early_in_window: totalEarly,
    total_late_in_window: totalLate,
    unchanged_signals: unchanged,
    disappeared_signals: disappeared,
    backfilled_signals: backfilled,
    shifted_signals: shifted,
    mutated_signals: mutated,
    causal_order_violations: causalOrderViolations,
    new_post_cutoff_signals: newPostCutoffSignals,
    disappeared_rate: roundHalfToEven(disappearedRate, 6),
    backfill_rate: roundHalfToEven(backfillRate, 6),
    shift_rate: roundHalfToEven(shiftRate, 6),
    mutation_rate: roundHalfToEven(mutationRate, 6),
    overall_repaint_rate: roundHalfToEven(overallRepaintRate, 6),
    status,
    passed,
    defects,
  };
}

function canonicalJsonString(value) {
  if (value === null) return "null";
  const t = typeof value;
  if (t === "boolean") return value ? "true" : "false";
  if (t === "string") return JSON.stringify(value);
  if (t === "bigint") return value.toString();
  if (t === "number") return formatCanonicalNumber(value);
  if (Array.isArray(value)) {
    const parts = new Array(value.length);
    for (let i = 0; i < value.length; i += 1) {
      parts[i] = canonicalJsonString(value[i]);
    }
    return `[${parts.join(",")}]`;
  }
  if (t === "object") {
    const keys = Object.keys(value).sort(cmpStr);
    const parts = new Array(keys.length);
    for (let i = 0; i < keys.length; i += 1) {
      const k = keys[i];
      parts[i] = `${JSON.stringify(k)}:${canonicalJsonString(value[k])}`;
    }
    return `{${parts.join(",")}}`;
  }
  throw new TypeError(`Unsupported type for canonical JSON serialization: ${t}`);
}

function parseSaltHex(saltHex) {
  if (typeof saltHex !== "string") {
    throw new TypeError("Salt hex must be a string.");
  }
  const cleaned = saltHex.trim().toLowerCase();
  if (cleaned.length !== SALT_BYTE_LENGTH * 2) {
    throw new Error(
      `Salt hex must be exactly ${SALT_BYTE_LENGTH * 2} hex chars (${SALT_BYTE_LENGTH} bytes), got ${cleaned.length} chars`
    );
  }
  if (!/^[0-9a-f]{64}$/.test(cleaned)) {
    throw new Error(`Invalid hexadecimal salt: ${JSON.stringify(saltHex)}`);
  }
  const saltBytes = new Uint8Array(SALT_BYTE_LENGTH);
  for (let i = 0; i < SALT_BYTE_LENGTH; i += 1) {
    saltBytes[i] = parseInt(cleaned.slice(i * 2, i * 2 + 2), 16);
  }
  return { saltHex: cleaned, saltBytes };
}

function generateSaltHex() {
  const buf = new Uint8Array(SALT_BYTE_LENGTH);
  if (globalThis.crypto && typeof globalThis.crypto.getRandomValues === "function") {
    globalThis.crypto.getRandomValues(buf);
  } else {
    throw new Error("Cryptographically secure random generator (crypto.getRandomValues) is unavailable.");
  }
  let hex = "";
  for (let i = 0; i < buf.length; i += 1) {
    hex += buf[i].toString(16).padStart(2, "0");
  }
  return hex;
}

async function computeBlindCommit(payload, saltHex = null) {
  const actualHex =
    saltHex !== null && saltHex !== undefined && String(saltHex).trim() !== ""
      ? parseSaltHex(String(saltHex)).saltHex
      : generateSaltHex();
  const { saltBytes } = parseSaltHex(actualHex);
  const enc = new TextEncoder();
  const domainBytes = enc.encode(BLIND_COMMIT_DOMAIN);
  const payloadBytes = enc.encode(canonicalJsonString(payload));
  const payloadSha256 = await sha256Hex(payloadBytes);

  const commitmentInput = new Uint8Array(domainBytes.length + saltBytes.length + payloadBytes.length);
  commitmentInput.set(domainBytes, 0);
  commitmentInput.set(saltBytes, domainBytes.length);
  commitmentInput.set(payloadBytes, domainBytes.length + saltBytes.length);
  const commitmentSha256 = await sha256Hex(commitmentInput);

  return {
    schema: BLIND_COMMIT_DOMAIN,
    hash_algorithm: "SHA-256",
    formula: 'SHA256("CHANPROOF_BLIND_COMMIT_V1" || 32-byte-salt || canonical_json(payload))',
    salt_hex: actualHex,
    payload_sha256: payloadSha256,
    commitment_sha256: commitmentSha256,
    canonical_payload_bytes: payloadBytes.length,
  };
}

async function verifyBlindCommit(payload, saltHex, expectedCommitmentSha256) {
  const { saltBytes } = parseSaltHex(saltHex);
  const enc = new TextEncoder();
  const domainBytes = enc.encode(BLIND_COMMIT_DOMAIN);
  const payloadBytes = enc.encode(canonicalJsonString(payload));
  const commitmentInput = new Uint8Array(domainBytes.length + saltBytes.length + payloadBytes.length);
  commitmentInput.set(domainBytes, 0);
  commitmentInput.set(saltBytes, domainBytes.length);
  commitmentInput.set(payloadBytes, domainBytes.length + saltBytes.length);
  const computed = await sha256Hex(commitmentInput);
  const expected = String(expectedCommitmentSha256 || "").trim().toLowerCase();
  if (computed.length !== expected.length) return false;
  let diff = 0;
  for (let i = 0; i < computed.length; i += 1) {
    diff |= computed.charCodeAt(i) ^ expected.charCodeAt(i);
  }
  return diff === 0;
}

async function buildAuditScorecard(summaryOrSummaries, mode = "standard") {
  const summaries = Array.isArray(summaryOrSummaries) ? summaryOrSummaries : [summaryOrSummaries];
  const unsigned = {
    schema: CSV_AUDIT_SCORECARD_SCHEMA,
    mode,
    governance: {
      LIVE_TRADING_APPROVED: "NO",
      real_capital_trades: 0,
      synthetic_samples_only: mode === "demo",
      third_party_scores_fabricated: false,
    },
    summary_count: summaries.length,
    summaries,
  };
  const digest = await sha256Hex(new TextEncoder().encode(canonicalJsonString(unsigned)));
  return {
    ...unsigned,
    scorecard_sha256: digest,
  };
}

async function buildAuditManifest(scorecard, options = {}) {
  const opts = typeof options === "string" ? { mode: options } : options || {};
  const mode = opts.mode !== undefined && opts.mode !== null ? opts.mode : scorecard.mode || "standard";
  const explicitSalt =
    opts.salt_hex !== undefined && opts.salt_hex !== null && String(opts.salt_hex).trim() !== ""
      ? String(opts.salt_hex)
      : null;

  const compactPayload = {
    schema: scorecard.schema,
    mode: scorecard.mode,
    governance: scorecard.governance,
    scorecard_sha256: scorecard.scorecard_sha256,
    case_metrics: scorecard.summaries.map((item) => ({
      case_name: item.case_name,
      platform: item.platform,
      early_csv_sha256: item.early_csv_sha256,
      late_csv_sha256: item.late_csv_sha256,
      cutoff_ts: item.cutoff_ts,
      total_early_in_window: item.total_early_in_window,
      total_late_in_window: item.total_late_in_window,
      unchanged_signals: item.unchanged_signals,
      disappeared_signals: item.disappeared_signals,
      backfilled_signals: item.backfilled_signals,
      shifted_signals: item.shifted_signals,
      mutated_signals: item.mutated_signals,
      causal_order_violations: item.causal_order_violations,
      new_post_cutoff_signals: item.new_post_cutoff_signals,
      overall_repaint_rate: item.overall_repaint_rate,
      status: item.status,
      passed: item.passed,
    })),
  };

  const effectiveSalt = explicitSalt !== null ? explicitSalt : mode === "demo" ? DEMO_SALT_HEX : null;
  const commitment = await computeBlindCommit(compactPayload, effectiveSalt);

  return {
    schema: MANIFEST_SCHEMA,
    mode,
    non_production_demo_salt: mode === "demo" && explicitSalt === null,
    governance: {
      LIVE_TRADING_APPROVED: "NO",
      real_capital_trades: 0,
    },
    commitment,
    payload: compactPayload,
  };
}

async function auditCsvBuffers(earlyBytes, lateBytes, options = {}) {
  const earlyFile = options.early_file || "early.csv";
  const lateFile = options.late_file || "late.csv";
  const requestedPlatform = validatePlatform(options.platform || "auto");
  const parseOpts = {
    platform: requestedPlatform,
    ts_col: options.ts_col || null,
    kind_col: options.kind_col || null,
    price_col: options.price_col || null,
    id_col: options.id_col || null,
    confirm_ts_col: options.confirm_ts_col || null,
  };
  const earlyParsed = await parseCsvSignalsFromBytes(earlyBytes, earlyFile, parseOpts);
  const lateParsed = await parseCsvSignalsFromBytes(lateBytes, lateFile, parseOpts);
  const resolvedPlatform =
    requestedPlatform !== "auto"
      ? requestedPlatform
      : earlyParsed.detected_platform !== "auto"
        ? earlyParsed.detected_platform
        : lateParsed.detected_platform;

  const stem = (name) => String(name).replace(/\.[^.]+$/, "");
  const caseName = options.case_name || `${stem(earlyFile)}_vs_${stem(lateFile)}`;
  const mode = options.mode || "standard";

  const summary = auditCsvRows(earlyParsed.rows, lateParsed.rows, {
    platform: resolvedPlatform,
    cutoff_ts: options.cutoff_ts || null,
    price_tol: options.price_tol !== undefined && options.price_tol !== null ? options.price_tol : 1e-6,
    case_name: caseName,
    early_file: earlyFile,
    late_file: lateFile,
    early_csv_sha256: earlyParsed.csv_sha256,
    late_csv_sha256: lateParsed.csv_sha256,
  });

  const scorecard = await buildAuditScorecard(summary, mode);
  const manifest = await buildAuditManifest(scorecard, {
    mode,
    salt_hex: options.salt_hex !== undefined ? options.salt_hex : null,
  });

  return {
    summary,
    scorecard,
    manifest,
    scorecard_sha256: scorecard.scorecard_sha256,
    commitment_sha256: manifest.commitment.commitment_sha256,
    early_meta: {
      file_name: earlyFile,
      encoding: earlyParsed.encoding,
      delimiter: earlyParsed.delimiter,
      detected_platform: earlyParsed.detected_platform,
      row_count: earlyParsed.rows.length,
      byte_length: earlyParsed.byte_length,
      csv_sha256: earlyParsed.csv_sha256,
      raw_headers: earlyParsed.raw_headers,
    },
    late_meta: {
      file_name: lateFile,
      encoding: lateParsed.encoding,
      delimiter: lateParsed.delimiter,
      detected_platform: lateParsed.detected_platform,
      row_count: lateParsed.rows.length,
      byte_length: lateParsed.byte_length,
      csv_sha256: lateParsed.csv_sha256,
      raw_headers: lateParsed.raw_headers,
    },
    early_decoded_text: earlyParsed.decoded_text,
    late_decoded_text: lateParsed.decoded_text,
  };
}

async function auditCsvBatch(pairs, options = {}) {
  if (!Array.isArray(pairs) || pairs.length === 0) {
    throw new Error("auditCsvBatch requires a non-empty array of snapshot pairs.");
  }
  const mode = options.mode || "standard";
  const summaries = [];
  const items = [];
  for (let i = 0; i < pairs.length; i += 1) {
    const pair = pairs[i];
    const pairSalt =
      options.salt_hex !== undefined
        ? options.salt_hex
        : pair.salt_hex !== undefined
          ? pair.salt_hex
          : null;
    const single = await auditCsvBuffers(pair.early_bytes, pair.late_bytes, {
      ...pair,
      mode,
      salt_hex: pairSalt,
    });
    summaries.push(single.summary);
    items.push(single);
  }
  const scorecard = await buildAuditScorecard(summaries, mode);
  const manifest = await buildAuditManifest(scorecard, {
    mode,
    salt_hex: options.salt_hex !== undefined ? options.salt_hex : null,
  });
  return {
    summaries,
    scorecard,
    manifest,
    scorecard_sha256: scorecard.scorecard_sha256,
    commitment_sha256: manifest.commitment.commitment_sha256,
    items,
  };
}

async function runBundledDemoSuite(options = {}) {
  const enc = new TextEncoder();
  const pairs = DEMO_SAMPLE_ORDER.map((key) => {
    const sample = DEMO_CSV_SAMPLES[key];
    return {
      case_name: sample.case_name,
      platform: sample.platform,
      early_file: sample.early_file,
      late_file: sample.late_file,
      early_bytes: enc.encode(sample.early_csv),
      late_bytes: enc.encode(sample.late_csv),
      cutoff_ts: options.cutoff_ts || null,
      price_tol: options.price_tol !== undefined && options.price_tol !== null ? options.price_tol : 1e-6,
    };
  });
  return auditCsvBatch(pairs, {
    mode: options.mode || "demo",
    salt_hex: options.salt_hex !== undefined ? options.salt_hex : null,
  });
}
/* CSV_AUDIT_CORE_END */

export {
  CSV_AUDIT_SCORECARD_SCHEMA,
  BLIND_COMMIT_DOMAIN,
  MANIFEST_SCHEMA,
  SALT_BYTE_LENGTH,
  DEMO_SALT_HEX,
  SUPPORTED_PLATFORMS,
  DEMO_SAMPLE_ORDER,
  DEMO_CSV_SAMPLES,
  sha256Hex,
  sha256HexFallback,
  roundHalfToEven,
  fmtFixed,
  fmt6,
  pythonFloatRepr,
  pyReprStr,
  parseTimestampToMicros,
  formatUtcIso,
  decodeCsvBytes,
  detectDelimiter,
  parseCsvRecords,
  parseCsvSignalsFromText,
  parseCsvSignalsFromBytes,
  auditCsvRows,
  buildAuditScorecard,
  buildAuditManifest,
  computeBlindCommit,
  verifyBlindCommit,
  parseSaltHex,
  generateSaltHex,
  auditCsvBuffers,
  auditCsvBatch,
  runBundledDemoSuite,
  canonicalJsonString,
};
