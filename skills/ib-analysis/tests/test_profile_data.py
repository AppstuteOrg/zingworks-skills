"""Tests for P1, the deterministic profiler.

The profiler is ground truth for every later phase, so these tests are mostly
about evidence fidelity: does it see currency, dates, keys and relationships
that are actually there, and does it avoid claiming ones that aren't.
"""
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import profile_data
from profile_data import (
    _numeric_from_text,
    _detect_unit_hint,
    profile_column,
    profile_directory,
)


# ------------------------------------------------------------------ fixtures

@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    d = tmp_path / "data"
    d.mkdir()
    return d


def write_csv(directory: Path, name: str, rows: str) -> Path:
    path = directory / name
    path.write_text(rows.strip() + "\n", encoding="utf-8")
    return path


# ------------------------------------------------- decorated-number parsing

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1234.5", 1234.5),
        ("1,234.50", 1234.50),
        ("₹1,234.50", 1234.50),
        ("$99", 99.0),
        ("€1.234,56", 1234.56),
        ("45%", 45.0),
        ("(250.00)", -250.0),
        ("Rs. 5,000", 5000.0),
        ("", None),
        ("not a number", None),
        ("N/A", None),
    ],
)
def test_numeric_from_text(raw, expected):
    value, _ = _numeric_from_text(raw)
    assert value == expected


def test_currency_symbol_is_captured_with_iso_code():
    _, markers = _numeric_from_text("₹1,234.50")
    assert markers["currency_symbol"] == "₹"
    assert markers["currency_code"] == "INR"
    assert markers["currency_confidence"] == "high"


def test_dollar_is_reported_ambiguous_not_guessed_as_usd():
    _, markers = _numeric_from_text("$1,000")
    assert markers["currency_symbol"] == "$"
    assert markers["currency_code"] is None
    assert markers["currency_confidence"] == "ambiguous"


def test_european_and_anglo_conventions_are_distinguished():
    _, euro = _numeric_from_text("1.234,56")
    _, anglo = _numeric_from_text("1,234.56")
    assert euro["decimal_convention"] == "european"
    assert anglo["decimal_convention"] == "anglo"


def test_accounting_negatives_are_flagged():
    value, markers = _numeric_from_text("(1,500.00)")
    assert value == -1500.0
    assert markers["accounting_negatives"] is True


# --------------------------------------------------------------- unit hints

def test_symbol_in_values_beats_name_inference():
    hint = _detect_unit_hint("whatever", [10.0], {"currency_symbol": "₹", "currency_code": "INR",
                                                          "currency_confidence": "high"})
    assert hint["kind"] == "currency"
    assert hint["confidence"] == "high"


def test_money_name_without_symbol_is_low_confidence():
    hint = _detect_unit_hint("total_revenue", [1000.0], {})
    assert hint["kind"] == "currency"
    assert hint["confidence"] == "low"
    assert hint["currency_code"] is None


def test_percentage_scale_is_inferred_from_range():
    fraction = _detect_unit_hint("conversion_rate", [0.12, 0.4], {})
    points = _detect_unit_hint("conversion_rate", [12.0, 40.0], {})
    assert fraction["scale"] == "fraction_0_1"
    assert points["scale"] == "percent_points"


def test_physical_unit_from_column_name():
    hint = _detect_unit_hint("distance_km", [12.0], {})
    assert hint["kind"] == "physical"
    assert hint["unit"] == "km"


def test_plain_column_gets_no_unit_hint():
    assert _detect_unit_hint("comment", [], {}) is None


# ---------------------------------------------------------- column profiling

def test_column_profile_counts_nulls_uniques_and_keys():
    frame = pd.DataFrame({"id": [1, 2, 3, 4], "grp": ["a", "a", "b", None]})
    id_profile = profile_column(frame["id"], "id", len(frame))
    grp_profile = profile_column(frame["grp"], "grp", len(frame))

    assert id_profile["is_candidate_key"] is True
    assert id_profile["looks_like_id"] is True
    assert grp_profile["is_candidate_key"] is False
    assert grp_profile["null_count"] == 1
    assert grp_profile["unique_count"] == 2
    assert {tv["value"] for tv in grp_profile["top_values"]} == {"a", "b"}


def test_uniqueness_alone_does_not_make_a_measure_a_key():
    """In a small table every column is distinct; a float measure that happens
    not to repeat must not be reported as a key."""
    frame = pd.DataFrame({"amount": [10.5, 20.25, 30.75], "note": ["a", "b", "c"]})

    amount = profile_column(frame["amount"], "amount", len(frame))
    note = profile_column(frame["note"], "note", len(frame))

    assert amount["is_unique"] is True          # mechanical fact preserved
    assert amount["is_candidate_key"] is False  # interpretation withheld
    assert note["is_unique"] is True
    assert note["is_candidate_key"] is False    # too few rows, not id-shaped


def test_id_named_column_is_a_key_even_in_a_small_table():
    frame = pd.DataFrame({"customer_id": ["C1", "C2", "C3"]})
    profile = profile_column(frame["customer_id"], "customer_id", len(frame))
    assert profile["is_candidate_key"] is True


def test_plain_unique_column_becomes_a_key_once_there_are_enough_rows():
    frame = pd.DataFrame({"code": [f"K{i}" for i in range(25)]})
    profile = profile_column(frame["code"], "code", len(frame))
    assert profile["is_candidate_key"] is True


def test_currency_stored_as_text_is_recognised_as_numeric():
    frame = pd.DataFrame({"amount": ["₹1,200.00", "₹950.50", "₹3,000.00"]})
    profile = profile_column(frame["amount"], "amount", len(frame))

    assert profile["dtype"] in ("float", "int")
    assert profile["stored_as_text"] is True
    assert profile["unit_hint"]["kind"] == "currency"
    assert profile["unit_hint"]["currency_code"] == "INR"
    assert profile["numeric"]["max"] == 3000.0


def test_date_column_detected_with_coverage():
    frame = pd.DataFrame({"order_date": ["2026-01-01", "2026-03-15", "2026-06-30"]})
    profile = profile_column(frame["order_date"], "order_date", len(frame))

    assert profile["dtype"] == "datetime"
    assert profile["datetime"]["coverage_days"] == 180
    assert profile["datetime"]["inferred_format"] == "%Y-%m-%d"


def test_sample_values_are_preserved_verbatim():
    frame = pd.DataFrame({"note": ["first", "second", "third"]})
    profile = profile_column(frame["note"], "note", len(frame))
    assert profile["sample_values"][:3] == ["first", "second", "third"]


# ------------------------------------------------------------ file profiling

def test_profiles_csv_end_to_end(data_dir: Path):
    write_csv(data_dir, "sales.csv", """
order_id,order_date,region,amount,margin_pct
1001,2026-01-05,North,"₹12,500.00",12.5
1002,2026-02-11,South,"₹8,300.50",9.0
1003,2026-03-02,North,"₹21,000.00",15.2
""")
    report = profile_directory(data_dir, max_rows=1000)
    assert report["file_count"] == 1
    entry = report["files"][0]

    assert entry["rows"] == 3
    assert entry["candidate_keys"] == ["order_id"]
    assert entry["date_columns"] == ["order_date"]
    assert "amount" in entry["monetary_columns"]

    by_name = {c["name"]: c for c in entry["column_profiles"]}
    assert by_name["amount"]["unit_hint"]["currency_code"] == "INR"
    assert by_name["margin_pct"]["unit_hint"]["kind"] == "percentage"
    assert by_name["region"]["top_values"]


def test_title_row_above_header_is_skipped(data_dir: Path):
    write_csv(data_dir, "report.csv", """
Quarterly Sales Export,,,
Generated 2026-01-01,,,
product,units,revenue
Widget,10,1000
Gadget,5,750
""")
    report = profile_directory(data_dir, max_rows=1000)
    entry = report["files"][0]

    assert entry["header_row"] == 2
    assert {c["name"] for c in entry["column_profiles"]} == {"product", "units", "revenue"}
    assert entry["rows"] == 2


def test_currency_code_column_is_surfaced(data_dir: Path):
    write_csv(data_dir, "invoices.csv", """
invoice_id,currency,total
INV1,USD,100
INV2,USD,250
INV3,EUR,300
""")
    entry = profile_directory(data_dir, max_rows=100)["files"][0]
    by_name = {c["name"]: c for c in entry["column_profiles"]}
    assert by_name["currency"]["currency_codes_present"] == ["EUR", "USD"]


def test_unreadable_file_warns_without_aborting(data_dir: Path):
    write_csv(data_dir, "good.csv", "a,b\n1,2")
    (data_dir / "broken.xlsx").write_bytes(b"this is not really an excel file")

    report = profile_directory(data_dir, max_rows=100)
    assert report["file_count"] == 1
    assert any("broken.xlsx" in w for w in report["warnings"])


def test_empty_directory_profiles_cleanly(data_dir: Path):
    report = profile_directory(data_dir, max_rows=100)
    assert report["file_count"] == 0
    assert report["files"] == []
    assert report["candidate_relationships"] == []


# ------------------------------------------------------------ excel handling

def test_every_excel_sheet_becomes_its_own_table(data_dir: Path):
    path = data_dir / "book.xlsx"
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame({"id": [1, 2], "name": ["a", "b"]}).to_excel(writer, sheet_name="customers", index=False)
        pd.DataFrame({"order_id": [10, 11], "qty": [1, 4]}).to_excel(writer, sheet_name="orders", index=False)

    report = profile_directory(data_dir, max_rows=100)
    sources = {f["source"] for f in report["files"]}
    assert sources == {"book.xlsx#customers", "book.xlsx#orders"}
    assert all(f["kind"] == "excel_sheet" for f in report["files"])


# ----------------------------------------------------- relationship detection

def test_relationship_found_by_real_value_overlap(data_dir: Path):
    write_csv(data_dir, "customers.csv", """
id,name
C1,Acme
C2,Globex
C3,Initech
""")
    write_csv(data_dir, "orders.csv", """
order_id,customer_id,amount
O1,C1,100
O2,C1,150
O3,C2,200
""")
    report = profile_directory(data_dir, max_rows=100)
    rels = report["candidate_relationships"]
    match = next(
        (r for r in rels if r["child_source"] == "orders.csv" and r["child_column"] == "customer_id"),
        None,
    )
    assert match is not None
    assert match["parent_source"] == "customers.csv"
    assert match["parent_column"] == "id"
    assert match["value_overlap_pct"] == 100.0
    assert match["confidence"] == "high"


def test_relationship_orientation_uses_row_uniqueness_not_set_overlap(data_dir: Path):
    """When both tables reference the same value set, overlap is 100% in both
    directions and says nothing about direction — the side with one row per
    value is the parent."""
    write_csv(data_dir, "customers.csv", """
customer_id,name
C1,Acme
C2,Globex
""")
    write_csv(data_dir, "orders.csv", """
order_id,customer_id,amount
O1,C1,100
O2,C1,150
O3,C2,200
O4,C2,250
""")
    rels = profile_directory(data_dir, max_rows=100)["candidate_relationships"]
    match = next(r for r in rels if {r["child_source"], r["parent_source"]} ==
                 {"orders.csv", "customers.csv"})

    assert match["child_source"] == "orders.csv"       # many side
    assert match["parent_source"] == "customers.csv"   # one side
    assert match["cardinality"] == "many-to-one"
    assert match["orientation_basis"] == "key_side"


def test_one_to_one_link_is_labelled_as_such(data_dir: Path):
    write_csv(data_dir, "employees.csv", "employee_id,name\nE1,Ann\nE2,Bo\nE3,Cy")
    write_csv(data_dir, "badges.csv", "employee_id,badge\nE1,B1\nE2,B2\nE3,B3")

    rels = profile_directory(data_dir, max_rows=100)["candidate_relationships"]
    match = next(r for r in rels if r["child_column"] == "employee_id"
                 and r["parent_column"] == "employee_id")

    assert match["cardinality"] == "one-to-one"
    assert match["orientation_basis"] == "both_unique"


def test_undetermined_direction_is_reported_with_low_confidence(data_dir: Path):
    """Neither side unique: direction is a guess and must be flagged as one."""
    write_csv(data_dir, "left.csv", "ref_id\nA\nA\nB\nB")
    write_csv(data_dir, "right.csv", "ref_id\nA\nA\nB\nB")

    rels = profile_directory(data_dir, max_rows=100)["candidate_relationships"]
    assert rels, "an overlapping pair should still be reported"
    assert rels[0]["orientation_basis"] == "undetermined"
    assert rels[0]["cardinality"] == "unknown"
    assert rels[0]["confidence"] == "low"


def test_unrelated_files_produce_no_relationship(data_dir: Path):
    write_csv(data_dir, "a.csv", "a_id\nX1\nX2")
    write_csv(data_dir, "b.csv", "b_id\nQ9\nQ8")
    report = profile_directory(data_dir, max_rows=100)
    assert report["candidate_relationships"] == []


# ------------------------------------------------------------------- the CLI

def test_cli_writes_valid_json(data_dir: Path, tmp_path: Path):
    write_csv(data_dir, "s.csv", "id,amount\n1,10\n2,20")
    out = tmp_path / "nested" / "profile.json"

    rc = profile_data.main(["--dir", str(data_dir), "--out", str(out)])

    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["file_count"] == 1
    assert payload["tool_version"] == profile_data.TOOL_VERSION


def test_cli_output_is_json_serialisable_with_all_types(data_dir: Path, capsys):
    write_csv(data_dir, "mixed.csv", """
id,when,amount,flag,note
1,2026-01-01,"₹5,000",True,alpha
2,2026-02-01,"₹7,500",False,beta
""")
    rc = profile_data.main(["--dir", str(data_dir)])
    assert rc == 0
    json.loads(capsys.readouterr().out)  # must not raise


def test_runs_as_a_subprocess(data_dir: Path):
    write_csv(data_dir, "s.csv", "id,v\n1,2")
    result = subprocess.run(
        [sys.executable, str(Path(profile_data.__file__)), "--dir", str(data_dir)],
        capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0
    assert json.loads(result.stdout)["file_count"] == 1
