"""Tests for the domain-dictionary validator.

The headline behaviour is the profile cross-check: a dictionary that invents a
column must fail, because every later phase would then plan work against a
column that does not exist.
"""
import json
from pathlib import Path

import validate_domain_dict
from validate_domain_dict import validate


def good_dict() -> dict:
    return {
        "domain": "Retail sales across two regions for 2026.",
        "data_set_files": {
            "sales.csv": {
                "description": "One row per completed order.",
                "columns": {
                    "order_id": "string | Unique identifier for each order.",
                    "amount": "float | Order value in Indian rupees, inclusive of tax.",
                },
                "underlying_conditions_about_dataset": ["one row per completed order"],
                "units": {
                    "amount": {"kind": "currency", "currency_code": "INR", "symbol": "₹"},
                },
            }
        },
    }


def profile_for(source: str = "sales.csv", columns=("order_id", "amount")) -> dict:
    return {
        "files": [
            {"source": source, "column_profiles": [{"name": c} for c in columns]}
        ]
    }


# --------------------------------------------------------------- shape rules

def test_valid_dictionary_passes():
    report = validate(good_dict())
    assert report["valid"] is True
    assert report["errors"] == []
    assert report["file_count"] == 1
    assert report["column_count"] == 2


def test_missing_domain_fails():
    d = good_dict()
    d["domain"] = "  "
    assert "domain" in " ".join(validate(d)["errors"])


def test_empty_data_set_files_fails():
    d = good_dict()
    d["data_set_files"] = {}
    assert validate(d)["valid"] is False


def test_column_must_use_pipe_form():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["amount"] = "just a description"
    assert any("'<dtype> | <description>'" in e for e in validate(d)["errors"])


def test_nested_column_object_is_rejected():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["amount"] = {"dtype": "float", "desc": "x"}
    assert any("must be a single string" in e for e in validate(d)["errors"])


def test_unknown_dtype_is_rejected():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["amount"] = "money | Order value."
    assert any("not one of" in e for e in validate(d)["errors"])


def test_empty_description_after_pipe_is_rejected():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["amount"] = "float |   "
    assert any("empty" in e for e in validate(d)["errors"])


def test_description_restating_column_name_warns():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["amount"] = "float | Column amount."
    report = validate(d)
    assert report["valid"] is True          # a warning, not a hard failure
    assert any("restates the column name" in w for w in report["warnings"])


def test_missing_conditions_key_is_an_error():
    d = good_dict()
    del d["data_set_files"]["sales.csv"]["underlying_conditions_about_dataset"]
    assert any("underlying_conditions_about_dataset" in e for e in validate(d)["errors"])


def test_conditions_must_be_a_list_of_strings():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["underlying_conditions_about_dataset"] = "one row per order"
    assert any("list of strings" in e for e in validate(d)["errors"])


def test_pkl_filename_warns_as_hosted_leftover():
    d = good_dict()
    d["data_set_files"]["sales.pkl"] = d["data_set_files"].pop("sales.csv")
    assert any(".pkl" in w for w in validate(d)["warnings"])


# --------------------------------------------------------------------- units

def test_unit_kind_must_be_known():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["units"]["amount"]["kind"] = "money"
    assert any("units" in e and "kind" in e for e in validate(d)["errors"])


def test_currency_without_code_or_symbol_warns():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["units"]["amount"] = {"kind": "currency"}
    assert any("neither a code nor a symbol" in w for w in validate(d)["warnings"])


def test_unit_for_unknown_column_warns():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["units"]["ghost"] = {"kind": "count"}
    assert any("no matching entry" in w for w in validate(d)["warnings"])


# ------------------------------------------------------------- relationships

def test_valid_relationship_passes():
    d = good_dict()
    d["data_set_files"]["customers.csv"] = {
        "description": "One row per customer.",
        "columns": {"id": "string | Unique customer identifier."},
        "underlying_conditions_about_dataset": [],
    }
    d["relationships"] = {"foreign_keys": [{
        "child_dataset": "sales.csv", "child_column": "order_id",
        "parent_dataset": "customers.csv", "parent_column": "id",
        "relationship_type": "aggregation", "cardinality": "many-to-one",
        "business_meaning": "Each order belongs to one customer.",
    }]}
    assert validate(d)["valid"] is True


def test_relationship_to_undeclared_file_fails():
    d = good_dict()
    d["relationships"] = {"foreign_keys": [{
        "child_dataset": "sales.csv", "child_column": "order_id",
        "parent_dataset": "ghost.csv", "parent_column": "id",
        "relationship_type": "aggregation", "cardinality": "many-to-one",
        "business_meaning": "x",
    }]}
    assert any("ghost.csv" in e for e in validate(d)["errors"])


def test_bad_relationship_type_and_cardinality_fail():
    d = good_dict()
    d["relationships"] = {"foreign_keys": [{
        "child_dataset": "sales.csv", "child_column": "order_id",
        "parent_dataset": "sales.csv", "parent_column": "order_id",
        "relationship_type": "association", "cardinality": "many-to-many",
        "business_meaning": "x",
    }]}
    errors = " ".join(validate(d)["errors"])
    assert "relationship_type" in errors and "cardinality" in errors


def test_empty_relationships_block_warns():
    d = good_dict()
    d["relationships"] = {"foreign_keys": []}
    assert any("omit the key entirely" in w for w in validate(d)["warnings"])


# ------------------------------------------------------- profile cross-check

def test_invented_column_is_rejected_against_the_profile():
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["profit_margin"] = "float | Margin per order."

    report = validate(d, profile_for())

    assert report["valid"] is False
    assert any("do not exist" in e and "profit_margin" in e for e in report["errors"])


def test_unknown_file_is_rejected_against_the_profile():
    d = good_dict()
    report = validate(d, profile_for(source="other.csv", columns=("a",)))
    assert report["valid"] is False
    assert any("not in the profile" in e for e in report["errors"])


def test_undescribed_columns_only_warn():
    report = validate(good_dict(), profile_for(columns=("order_id", "amount", "region", "order_date")))
    assert report["valid"] is True
    assert any("undescribed" in w for w in report["warnings"])


def test_table_missing_from_dictionary_warns():
    profile = {
        "files": [
            {"source": "sales.csv", "column_profiles": [{"name": "order_id"}, {"name": "amount"}]},
            {"source": "returns.csv", "column_profiles": [{"name": "rid"}]},
        ]
    }
    report = validate(good_dict(), profile)
    assert any("missing from the dictionary" in w for w in report["warnings"])


def test_matching_dictionary_and_profile_is_clean():
    report = validate(good_dict(), profile_for())
    assert report["valid"] is True
    assert not [w for w in report["warnings"] if "undescribed" in w]


# ------------------------------------------------------------------- the CLI

def test_cli_accepts_valid_dictionary(tmp_path: Path, capsys):
    path = tmp_path / "domain_dictionary.json"
    path.write_text(json.dumps(good_dict()), encoding="utf-8")

    rc = validate_domain_dict.main(["--dict", str(path)])

    assert rc == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True


def test_cli_rejects_invalid_json(tmp_path: Path, capsys):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")

    rc = validate_domain_dict.main(["--dict", str(path)])

    assert rc == 1
    assert "Invalid JSON" in capsys.readouterr().out


def test_cli_cross_checks_with_profile(tmp_path: Path, capsys):
    d = good_dict()
    d["data_set_files"]["sales.csv"]["columns"]["ghost"] = "float | Not real."
    dict_path = tmp_path / "d.json"
    dict_path.write_text(json.dumps(d), encoding="utf-8")
    profile_path = tmp_path / "p.json"
    profile_path.write_text(json.dumps(profile_for()), encoding="utf-8")

    rc = validate_domain_dict.main(["--dict", str(dict_path), "--profile", str(profile_path)])

    assert rc == 1
    assert "ghost" in capsys.readouterr().out


def test_cli_reports_missing_file(tmp_path: Path, capsys):
    rc = validate_domain_dict.main(["--dict", str(tmp_path / "nope.json")])
    assert rc == 1
    assert "not found" in capsys.readouterr().out.lower()
