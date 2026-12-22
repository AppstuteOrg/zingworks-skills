#!/usr/bin/env python3
"""
P1 — deterministic data profiler for the ib-skill analysis pipeline.

Emits the evidence every later phase reasons over: per-column dtype, null and
unique counts, sample values, ranges, candidate keys, and — critically —
currency/unit hints, so monetary values are never rendered as bare numbers
later on.

This step is deliberately NOT a model call. It must produce identical output
for identical input every run; everything downstream treats it as ground truth.

Usage:
    python profile_data.py --dir .
    python profile_data.py --dir ./data --out .ib/run-1/profile.json
    python profile_data.py --check          # verify dependencies only

Reads *.csv, *.tsv, *.xlsx, *.xls (every sheet). Nothing is sent anywhere —
this only reads local files and writes local JSON.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

TOOL_VERSION = "0.1.0"

# Below this row count, "every value is distinct" is coincidence rather than
# evidence of a key, so uniqueness only counts when the name also reads like
# an identifier.
MIN_ROWS_FOR_KEY_INFERENCE = 10

# ---------------------------------------------------------------- dependencies

REQUIRED = {
    "pandas": "pandas",
    "numpy": "numpy",
}
OPTIONAL = {
    "openpyxl": "openpyxl (needed for .xlsx files)",
}


def check_dependencies(quiet: bool = False) -> list[str]:
    """Return a list of missing requirements, printing actionable guidance."""
    missing: list[str] = []
    for mod, label in REQUIRED.items():
        try:
            __import__(mod)
        except ImportError:
            missing.append(label)
    if missing and not quiet:
        print(
            "Missing required packages: "
            + ", ".join(missing)
            + "\n\nInstall them with:\n    pip install pandas numpy openpyxl\n",
            file=sys.stderr,
        )
    return missing


# --------------------------------------------------------------- unit dete
# Symbol -> (ISO code, confidence). '$' is deliberately reported as ambiguous:
# claiming USD for an Australian or Canadian dataset is worse than saying
# "dollar, currency not determinable from the data".
CURRENCY_SYMBOLS: list[tuple[str, str | None, str]] = [
    ("₹", "INR", "high"),
    ("€", "EUR", "high"),
    ("£", "GBP", "high"),
    ("¥", "JPY", "medium"),
    ("₩", "KRW", "high"),
    ("₽", "RUB", "high"),
    ("₪", "ILS", "high"),
    ("₺", "TRY", "high"),
    ("R$", "BRL", "high"),
    ("US$", "USD", "high"),
    ("A$", "AUD", "high"),
    ("C$", "CAD", "high"),
    ("Rs.", "INR", "high"),
    ("Rs", "INR", "medium"),
    ("$", None, "ambiguous"),
]

ISO_CURRENCY_CODES = {
    "USD", "EUR", "GBP", "INR", "JPY", "AUD", "CAD", "CHF", "CNY", "SEK",
    "NZD", "MXN", "SGD", "HKD", "NOK", "KRW", "TRY", "RUB", "BRL", "ZAR",
    "AED", "SAR", "THB", "MYR", "IDR", "PHP", "PLN", "DKK", "ILS", "CZK",
}

MONEY_NAME_PAT = re.compile(
    r"(?:^|[_\s\-])(?:amount|amt|price|cost|revenue|sales|margin|fee|fees|salary|"
    r"payment|paid|total|subtotal|balance|spend|budget|gmv|arr|mrr|income|"
    r"expense|charge|value|turnover|profit|loss|discount|tax|premium)(?:$|[_\s\-])",
    re.I,
)
PERCENT_NAME_PAT = re.compile(r"(?:^|[_\s\-])(?:pct|percent|percentage|rate|ratio|share)(?:$|[_\s\-])|%", re.I)
COUNT_NAME_PAT = re.compile(
    r"(?:^|[_\s\-])(?:count|qty|quantity|units|number|num|no|orders|items|visits|clicks|"
    r"sessions|users|customers|employees|headcount)(?:$|[_\s\-])",
    re.I,
)
UNIT_NAME_PAT = re.compile(
    r"(?:^|[_\s\-\(])(kg|kgs|g|grams?|lb|lbs|ton|tons|tonnes?|km|kms|m|meters?|mi|miles?|"
    r"ft|feet|l|litres?|liters?|ml|gal|gallons?|hr|hrs|hours?|min|mins|minutes?|sec|secs|"
    r"seconds?|days?|weeks?|months?|years?)(?:$|[\s\-\)])",
    re.I,
)
ID_NAME_PAT = re.compile(r"(?:^id$|_id$|id$|^key$|_key$|code$|_no$|number$|^uuid$|guid$)", re.I)
CURRENCY_COL_NAME_PAT = re.compile(r"(?:^|[_\s\-])(?:currency|ccy|curr)(?:$|[_\s\-])", re.I)

# 1.234,56 (European) vs 1,234.56 (Anglo)
EURO_NUM_PAT = re.compile(r"^-?\d{1,3}(?:\.\d{3})+,\d+$")
ANGLO_NUM_PAT = re.compile(r"^-?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")

DATE_FORMATS = [
    ("%Y-%m-%d", re.compile(r"^\d{4}-\d{2}-\d{2}$")),
    ("%d/%m/%Y", re.compile(r"^\d{2}/\d{2}/\d{4}$")),
    ("%m/%d/%Y", re.compile(r"^\d{2}/\d{2}/\d{4}$")),
    ("%Y/%m/%d", re.compile(r"^\d{4}/\d{2}/\d{2}$")),
    ("%d-%m-%Y", re.compile(r"^\d{2}-\d{2}-\d{4}$")),
    ("%d %b %Y", re.compile(r"^\d{1,2} [A-Za-z]{3} \d{4}$")),
    ("%Y-%m-%d %H:%M:%S", re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")),
]


def _strip_currency(text: str) -> tuple[str, str | None, str | None, str]:
    """Strip a currency marker. Returns (remainder, symbol, iso_code, confidence)."""
    s = text.strip()
    for symbol, code, confidence in CURRENCY_SYMBOLS:
        if s.startswith(symbol):
            return s[len(symbol):].strip(), symbol, code, confidence
        if s.endswith(symbol):
            return s[: -len(symbol)].strip(), symbol, code, confidence
    return s, None, None, "none"


def _numeric_from_text(text: str) -> tuple[float | None, dict[str, Any]]:
    """Parse a possibly-decorated numeric string. Returns (value, markers)."""
    markers: dict[str, Any] = {}
    s = str(text).strip()
    if not s:
        return None, markers

    negative_parens = s.startswith("(") and s.endswith(")")
    if negative_parens:
        s = s[1:-1].strip()
        markers["accounting_negatives"] = True

    s, symbol, code, confidence = _strip_currency(s)
    if symbol:
        markers["currency_symbol"] = symbol
        markers["currency_code"] = code
        markers["currency_confidence"] = confidence

    if s.endswith("%"):
        markers["percent_sign"] = True
        s = s[:-1].strip()

    if EURO_NUM_PAT.match(s):
        markers["decimal_convention"] = "european"
        s = s.replace(".", "").replace(",", ".")
    elif ANGLO_NUM_PAT.match(s):
        markers["decimal_convention"] = "anglo"
        s = s.replace(",", "")
    else:
        s = s.replace(",", "") if s.count(",") == 0 else s

    s = s.replace(" ", "")
    try:
        value = float(s)
    except ValueError:
        return None, markers
    if negative_parens:
        value = -value
    return value, markers


def _detect_unit_hint(
    name: str, numeric_values: list[float], markers: dict[str, Any]
) -> dict[str, Any] | None:
    """Work out what a number *means* — currency, percentage, count, or physical unit."""
    # 1. Hard evidence: a currency symbol actually present in the values.
    if markers.get("currency_symbol"):
        return {
            "kind": "currency",
            "symbol": markers["currency_symbol"],
            "currency_code": markers.get("currency_code"),
            "confidence": markers.get("currency_confidence", "medium"),
            "evidence": "currency symbol present in the raw values",
            "decimal_convention": markers.get("decimal_convention"),
            "accounting_negatives": markers.get("accounting_negatives", False),
        }

    # 2. A percent sign in the values is equally hard evidence.
    if markers.get("percent_sign"):
        return {
            "kind": "percentage",
            "scale": "percent_points",
            "confidence": "high",
            "evidence": "percent sign present in the raw values",
        }

    # 3. Name-based inference — weaker, and labelled as such.
    if PERCENT_NAME_PAT.search(name):
        scale = "unknown"
        if numeric_values:
            top = max(abs(v) for v in numeric_values)
            scale = "fraction_0_1" if top <= 1.0 else ("percent_points" if top <= 100.0 else "unknown")
        return {
            "kind": "percentage",
            "scale": scale,
            "confidence": "medium",
            "evidence": "column name suggests a rate or percentage",
        }

    if MONEY_NAME_PAT.search(name):
        return {
            "kind": "currency",
            "symbol": None,
            "currency_code": None,
            "confidence": "low",
            "evidence": "column name suggests a monetary measure, but no currency appears in the data",
        }

    unit_match = UNIT_NAME_PAT.search(name)
    if unit_match:
        return {
            "kind": "physical",
            "unit": unit_match.group(1).lower(),
            "confidence": "medium",
            "evidence": "unit appears in the column name",
        }

    if COUNT_NAME_PAT.search(name):
        return {"kind": "count", "confidence": "medium", "evidence": "column name suggests a count"}

    return None


# ------------------------------------------------------------------ profiling


def _json_safe(value: Any) -> Any:
    """Make numpy/pandas scalars JSON-serialisable and NaN-free."""
    import numpy as np

    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        f = float(value)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float):
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (str, int, bool)):
        return value
    return str(value)


def _descriptive_dtype(series) -> str:
    import pandas as pd

    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "int"
    if pd.api.types.is_float_dtype(series):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    return "string"


def _try_datetime(non_null_raw: list[str]) -> tuple[bool, str | None]:
    """Detect a date column from raw text, returning (is_date, inferred_format)."""
    if not non_null_raw:
        return False, None
    sample = non_null_raw[:50]
    for fmt, pattern in DATE_FORMATS:
        if all(pattern.match(v) for v in sample):
            hits = 0
            for v in sample:
                try:
                    datetime.strptime(v[:19] if len(fmt) > 10 else v, fmt)
                    hits += 1
                except ValueError:
                    pass
            if hits >= max(1, int(len(sample) * 0.9)):
                return True, fmt
    return False, None


def profile_column(series, name: str, row_count: int) -> dict[str, Any]:
    import pandas as pd

    non_null = series.dropna()
    null_count = int(row_count - len(non_null))
    unique_count = int(non_null.nunique())
    raw_samples = [str(v) for v in non_null.head(8).tolist()]

    profile: dict[str, Any] = {
        "name": name,
        "dtype": _descriptive_dtype(series),
        "pandas_dtype": str(series.dtype),
        "non_null": int(len(non_null)),
        "null_count": null_count,
        "null_pct": round(100.0 * null_count / row_count, 2) if row_count else 0.0,
        "unique_count": unique_count,
        "unique_pct": round(100.0 * unique_count / len(non_null), 2) if len(non_null) else 0.0,
        "sample_values": raw_samples[:5],
        # Mechanical fact, kept separate from the interpretation below.
        "is_unique": bool(row_count > 1 and null_count == 0 and unique_count == row_count),
        "looks_like_id": bool(ID_NAME_PAT.search(name)),
    }

    numeric_values: list[float] = []
    markers: dict[str, Any] = {}

    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        numeric_values = [float(v) for v in non_null.tolist()[:5000]]
    elif profile["dtype"] == "string" and len(non_null):
        # Text that is really a decorated number (currency, thousands separators,
        # percentages, accounting negatives) — this is where currency is caught.
        text_sample = [str(v) for v in non_null.head(200).tolist()]
        parsed, local_markers = [], {}
        for raw in text_sample:
            value, m = _numeric_from_text(raw)
            if value is not None:
                parsed.append(value)
                for k, v in m.items():
                    local_markers.setdefault(k, v)
        if parsed and len(parsed) >= max(1, int(len(text_sample) * 0.9)):
            markers = local_markers
            numeric_values = parsed
            profile["dtype"] = "float" if any(v != int(v) for v in parsed) else "int"
            profile["stored_as_text"] = True

    is_date, date_format = (False, None)
    if profile["dtype"] == "string" and len(non_null):
        is_date, date_format = _try_datetime([str(v) for v in non_null.head(50).tolist()])
        if is_date:
            profile["dtype"] = "datetime"
            profile["stored_as_text"] = True

    if numeric_values:
        srt = sorted(numeric_values)
        mid = len(srt) // 2
        profile["numeric"] = {
            "min": _json_safe(min(srt)),
            "max": _json_safe(max(srt)),
            "mean": _json_safe(sum(srt) / len(srt)),
            "median": _json_safe(srt[mid] if len(srt) % 2 else (srt[mid - 1] + srt[mid]) / 2),
            "zeros": sum(1 for v in srt if v == 0),
            "negatives": sum(1 for v in srt if v < 0),
            "sampled": len(numeric_values) < len(non_null),
        }

    if profile["dtype"] == "datetime":
        try:
            as_dt = pd.to_datetime(non_null, errors="coerce", format=date_format) if date_format else pd.to_datetime(non_null, errors="coerce")
            valid = as_dt.dropna()
            if len(valid):
                profile["datetime"] = {
                    "min": _json_safe(valid.min()),
                    "max": _json_safe(valid.max()),
                    "coverage_days": int((valid.max() - valid.min()).days),
                    "inferred_format": date_format,
                }
        except Exception:
            pass

    # Categorical-looking columns: show the actual values, which is what the
    # domain-dictionary phase needs to describe them properly.
    if profile["dtype"] == "string" and unique_count and unique_count <= 25:
        counts = non_null.astype(str).value_counts().head(10)
        profile["top_values"] = [
            {"value": str(idx), "count": int(cnt)} for idx, cnt in counts.items()
        ]

    unit_hint = _detect_unit_hint(name, numeric_values, markers)
    if unit_hint:
        profile["unit_hint"] = unit_hint

    # Uniqueness alone is weak evidence: in a small table every column looks
    # unique, and a float measure that happens not to repeat is not a key.
    # Require an identifier-shaped type, plus either a name that reads like an
    # identifier or enough rows for uniqueness to mean something.
    profile["is_candidate_key"] = bool(
        profile["is_unique"]
        and profile["dtype"] in ("int", "string")
        and (unit_hint or {}).get("kind") not in ("currency", "percentage")
        and (profile["looks_like_id"] or row_count >= MIN_ROWS_FOR_KEY_INFERENCE)
    )

    # A column literally holding ISO currency codes tells later phases which
    # currency the money columns in the same file are denominated in.
    if profile["dtype"] == "string" and CURRENCY_COL_NAME_PAT.search(name):
        codes = {str(v).strip().upper() for v in non_null.head(200).tolist()}
        found = sorted(codes & ISO_CURRENCY_CODES)
        if found:
            profile["currency_codes_present"] = found

    return profile


def _sha256(path: Path, limit: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        h.update(fh.read(limit))
    return h.hexdigest()[:32]


def _find_header_row(frame_no_header, max_scan: int = 10) -> int:
    """Find the real header row when a file starts with title/blank rows."""
    import pandas as pd

    best_row, best_score = 0, -1.0
    for idx in range(min(max_scan, len(frame_no_header))):
        row = frame_no_header.iloc[idx]
        non_null = row.notna().sum()
        if non_null < 2:
            continue
        values = [str(v).strip() for v in row.tolist() if pd.notna(v)]
        distinct = len(set(values)) / max(1, len(values))
        texty = sum(1 for v in values if not _is_number_like(v)) / max(1, len(values))
        fill = non_null / max(1, len(row))
        score = fill + distinct + texty
        if score > best_score:
            best_score, best_row = score, idx
        if fill > 0.9 and distinct > 0.9 and texty > 0.6:
            return idx
    return best_row


def _is_number_like(value: str) -> bool:
    return _numeric_from_text(value)[0] is not None


def profile_tabular(frame, *, source: str, kind: str, sheet: str | None,
                    path: Path | None, header_row: int, sampled: bool,
                    total_rows: int | None = None) -> dict[str, Any]:
    row_count = int(len(frame))
    columns = [profile_column(frame[col], str(col), row_count) for col in frame.columns]

    entry: dict[str, Any] = {
        "source": source,
        "kind": kind,
        "rows": total_rows if total_rows is not None else row_count,
        "rows_profiled": row_count,
        "sampled": sampled,
        "columns": len(frame.columns),
        "header_row": header_row,
        "column_profiles": columns,
        "candidate_keys": [c["name"] for c in columns if c["is_candidate_key"]],
        "date_columns": [c["name"] for c in columns if c["dtype"] == "datetime"],
        "measure_columns": [
            c["name"] for c in columns
            if c["dtype"] in ("int", "float") and not c["is_candidate_key"] and not c["looks_like_id"]
        ],
        "monetary_columns": [
            c["name"] for c in columns if (c.get("unit_hint") or {}).get("kind") == "currency"
        ],
    }
    if sheet is not None:
        entry["sheet"] = sheet
    if path is not None and path.exists():
        entry["size_bytes"] = path.stat().st_size
        entry["sha256"] = _sha256(path)
    return entry


def _read_csv(path: Path, max_rows: int) -> tuple[Any, int, bool, int]:
    import pandas as pd

    sep = "\t" if path.suffix.lower() == ".tsv" else ","
    probe = pd.read_csv(path, sep=sep, header=None, nrows=15, dtype=str,
                        keep_default_na=True, on_bad_lines="skip", engine="python")
    header_row = _find_header_row(probe)

    frame = pd.read_csv(path, sep=sep, header=header_row, nrows=max_rows,
                        on_bad_lines="skip", engine="python")
    sampled = len(frame) >= max_rows
    total = len(frame)
    if sampled:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            total = sum(1 for _ in fh) - 1 - header_row
    return frame, total, sampled, header_row


def _read_excel_sheets(path: Path, max_rows: int) -> list[tuple[str, Any, int, bool, int]]:
    import pandas as pd

    out = []
    book = pd.ExcelFile(path)
    for sheet in book.sheet_names:
        probe = pd.read_excel(book, sheet_name=sheet, header=None, nrows=15, dtype=str)
        if probe.empty:
            continue
        header_row = _find_header_row(probe)
        frame = pd.read_excel(book, sheet_name=sheet, header=header_row, nrows=max_rows)
        if frame.empty:
            continue
        out.append((sheet, frame, len(frame), len(frame) >= max_rows, header_row))
    return out


def detect_relationships(files: list[dict[str, Any]], frames: dict[str, Any]) -> list[dict[str, Any]]:
    """Find likely joins by measuring real value overlap, not just name similarity.

    Deterministic evidence beats the model guessing at relationships later.
    """
    candidates: list[dict[str, Any]] = []
    keyish: dict[str, list[str]] = {}
    meta: dict[tuple[str, str], dict[str, Any]] = {}
    for entry in files:
        src = entry["source"]
        keyish[src] = [
            c["name"] for c in entry["column_profiles"]
            if (c["looks_like_id"] or c["is_candidate_key"]) and c["dtype"] in ("int", "float", "string")
        ]
        for c in entry["column_profiles"]:
            meta[(src, c["name"])] = c

    sources = [e["source"] for e in files]
    for i, left_src in enumerate(sources):
        for right_src in sources[i + 1:]:
            for left_col in keyish.get(left_src, []):
                for right_col in keyish.get(right_src, []):
                    left_values = _value_set(frames[left_src], left_col)
                    right_values = _value_set(frames[right_src], right_col)
                    if not left_values or not right_values:
                        continue
                    shared = left_values & right_values
                    if not shared:
                        continue
                    left_covered = len(shared) / len(left_values)
                    right_covered = len(shared) / len(right_values)
                    if left_covered < 0.30 and right_covered < 0.30:
                        continue

                    # Orientation is decided by which side holds one row per
                    # value, not by set overlap: when both tables reference the
                    # same 40 customers, the value *sets* are identical in both
                    # directions and overlap says nothing about direction.
                    left_is_key = _is_keylike(meta.get((left_src, left_col)))
                    right_is_key = _is_keylike(meta.get((right_src, right_col)))

                    if left_is_key and not right_is_key:
                        parent, child = (left_src, left_col), (right_src, right_col)
                        cardinality, orientation = "many-to-one", "key_side"
                    elif right_is_key and not left_is_key:
                        parent, child = (right_src, right_col), (left_src, left_col)
                        cardinality, orientation = "many-to-one", "key_side"
                    elif left_is_key and right_is_key:
                        # Both unique — a one-to-one link. Treat the larger
                        # table as the child so the join reads naturally.
                        if len(left_values) >= len(right_values):
                            parent, child = (right_src, right_col), (left_src, left_col)
                        else:
                            parent, child = (left_src, left_col), (right_src, right_col)
                        cardinality, orientation = "one-to-one", "both_unique"
                    else:
                        # Neither side is a key — direction is a guess, so say so.
                        if right_covered >= left_covered:
                            parent, child = (left_src, left_col), (right_src, right_col)
                        else:
                            parent, child = (right_src, right_col), (left_src, left_col)
                        cardinality, orientation = "unknown", "undetermined"

                    child_src2, child_col2 = child
                    parent_src2, parent_col2 = parent
                    child_set = left_values if child == (left_src, left_col) else right_values
                    overlap = len(shared) / len(child_set)

                    name_match = _name_affinity(child_col2, parent_col2, parent_src2)
                    if orientation == "undetermined":
                        confidence = "low"
                    elif overlap >= 0.9 and name_match != "none":
                        confidence = "high"
                    elif overlap >= 0.6:
                        confidence = "medium"
                    else:
                        confidence = "low"

                    candidates.append({
                        "child_source": child_src2,
                        "child_column": child_col2,
                        "parent_source": parent_src2,
                        "parent_column": parent_col2,
                        "value_overlap_pct": round(overlap * 100, 1),
                        "cardinality": cardinality,
                        "orientation_basis": orientation,
                        "name_affinity": name_match,
                        "confidence": confidence,
                    })
    candidates.sort(key=lambda c: c["value_overlap_pct"], reverse=True)
    return candidates[:40]


def _is_keylike(column_profile: dict[str, Any] | None) -> bool:
    """True when the column holds one row per value — the parent side of a join."""
    if not column_profile:
        return False
    return bool(column_profile.get("is_candidate_key") or column_profile.get("is_unique"))


def _value_set(frame, column: str, limit: int = 20000) -> set[str]:
    if column not in frame.columns:
        return set()
    series = frame[column].dropna().head(limit)
    return {str(v).strip() for v in series.tolist()}


def _name_affinity(child_col: str, parent_col: str, parent_source: str) -> str:
    c, p = child_col.lower(), parent_col.lower()
    if c == p:
        return "exact"
    stem = Path(parent_source.split("#")[0]).stem.lower().rstrip("s")
    if stem and stem in c and ("id" in c or "key" in c or "code" in c):
        return "entity_named"
    if c.replace("_", "") == p.replace("_", ""):
        return "normalised"
    return "none"


def profile_directory(directory: Path, max_rows: int) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    frames: dict[str, Any] = {}
    warnings: list[str] = []

    targets = sorted(
        [p for p in directory.iterdir()
         if p.is_file() and p.suffix.lower() in (".csv", ".tsv", ".xlsx", ".xls")]
    )

    for path in targets:
        try:
            if path.suffix.lower() in (".csv", ".tsv"):
                frame, total, sampled, header_row = _read_csv(path, max_rows)
                if frame.empty:
                    warnings.append(f"{path.name}: no rows found, skipped")
                    continue
                source = path.name
                files.append(profile_tabular(frame, source=source, kind="csv", sheet=None,
                                             path=path, header_row=header_row,
                                             sampled=sampled, total_rows=total))
                frames[source] = frame
            else:
                sheets = _read_excel_sheets(path, max_rows)
                if not sheets:
                    warnings.append(f"{path.name}: no readable sheets, skipped")
                for sheet, frame, total, sampled, header_row in sheets:
                    source = f"{path.name}#{sheet}"
                    files.append(profile_tabular(frame, source=source, kind="excel_sheet",
                                                 sheet=sheet, path=path, header_row=header_row,
                                                 sampled=sampled, total_rows=total))
                    frames[source] = frame
        except Exception as exc:  # a bad file must not abort the whole profile
            warnings.append(f"{path.name}: could not be read ({type(exc).__name__}: {exc})")

    relationships = detect_relationships(files, frames) if len(files) > 1 else []

    return {
        "tool_version": TOOL_VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(directory.resolve()),
        "file_count": len(files),
        "files": files,
        "candidate_relationships": relationships,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Profile CSV/Excel files for the ib-skill pipeline.")
    parser.add_argument("--dir", default=".", help="directory containing the data files")
    parser.add_argument("--out", default=None, help="write JSON here instead of stdout")
    parser.add_argument("--max-rows", type=int, default=200_000, help="max rows read per table")
    parser.add_argument("--check", action="store_true", help="verify dependencies and exit")
    args = parser.parse_args(argv)

    if args.check:
        missing = check_dependencies()
        if missing:
            return 2
        print("dependencies ok")
        return 0

    if check_dependencies():
        return 2

    directory = Path(args.dir).expanduser()
    if not directory.is_dir():
        print(f"Not a directory: {directory}", file=sys.stderr)
        return 1

    report = profile_directory(directory, args.max_rows)

    if report["file_count"] == 0:
        print(f"No CSV/Excel files found in {directory.resolve()}", file=sys.stderr)

    payload = json.dumps(report, indent=2, default=_json_safe)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")
        print(f"Wrote {out_path} — {report['file_count']} table(s) profiled")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
