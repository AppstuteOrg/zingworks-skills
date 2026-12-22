#!/usr/bin/env python3
"""
Validator for the ib-skill domain dictionary (phase P2).

Two jobs:

1. **Shape.** The dictionary is consumed by every later phase, so the exact
   keys and the `"<dtype> | <description>"` column form are enforced rather
   than hoped for.
2. **Truthfulness.** When given the profile, it cross-checks that every file
   and column actually exists in the data. A dictionary describing a column
   that isn't there is worse than no dictionary — it sends the analysis
   phases looking for something that will never be found.

Usage:
    python validate_domain_dict.py --dict domain_dictionary.json
    python validate_domain_dict.py --dict domain_dictionary.json --profile .ib/run-1/profile.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

TOOL_VERSION = "0.1.0"

ALLOWED_DTYPES = {"int", "float", "string", "datetime", "boolean"}
ALLOWED_RELATIONSHIP_TYPES = {"aggregation", "composition"}
ALLOWED_CARDINALITIES = {"many-to-one", "one-to-one", "one-to-many"}
ALLOWED_UNIT_KINDS = {"currency", "percentage", "count", "physical"}

LAZY_DESCRIPTION_PREFIXES = ("column ", "the column ", "this column ", "field ", "the field ")


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate(dictionary: Any, profile: dict[str, Any] | None = None) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(dictionary, dict):
        return {"valid": False, "errors": ["Top level must be a JSON object."], "warnings": []}

    if not _is_nonempty_str(dictionary.get("domain")):
        errors.append("`domain` must be a non-empty string describing the overall dataset.")

    files = dictionary.get("data_set_files")
    if not isinstance(files, dict) or not files:
        errors.append("`data_set_files` must be a non-empty object keyed by filename.")
        files = {}

    for filename, entry in files.items():
        where = f"data_set_files['{filename}']"

        if filename.endswith(".pkl"):
            warnings.append(
                f"{where}: '.pkl' naming comes from the hosted product — use the real local "
                f"filename (e.g. 'sales.csv' or 'book.xlsx#Sheet1')."
            )

        if not isinstance(entry, dict):
            errors.append(f"{where} must be an object.")
            continue

        if not _is_nonempty_str(entry.get("description")):
            errors.append(f"{where}.description must be a non-empty string.")

        columns = entry.get("columns")
        if not isinstance(columns, dict) or not columns:
            errors.append(f"{where}.columns must be a non-empty object.")
            columns = {}

        for column, value in columns.items():
            col_where = f"{where}.columns['{column}']"
            if not isinstance(value, str):
                errors.append(
                    f"{col_where} must be a single string of the form '<dtype> | <description>', "
                    f"not {type(value).__name__}."
                )
                continue
            if " | " not in value:
                errors.append(f"{col_where} must use the exact form '<dtype> | <description>'.")
                continue
            dtype, _, description = value.partition(" | ")
            if dtype.strip().lower() not in ALLOWED_DTYPES:
                errors.append(
                    f"{col_where}: dtype '{dtype.strip()}' is not one of {sorted(ALLOWED_DTYPES)}."
                )
            if not description.strip():
                errors.append(f"{col_where}: the description after '|' is empty.")
            elif description.strip().lower().startswith(LAZY_DESCRIPTION_PREFIXES):
                warnings.append(
                    f"{col_where}: description restates the column name instead of its business "
                    f"meaning — rewrite it to say what the value represents."
                )

        conditions = entry.get("underlying_conditions_about_dataset")
        if conditions is None:
            errors.append(f"{where}.underlying_conditions_about_dataset is required (use [] if none apply).")
        elif not isinstance(conditions, list) or not all(isinstance(c, str) for c in conditions):
            errors.append(f"{where}.underlying_conditions_about_dataset must be a list of strings.")

        units = entry.get("units")
        if units is not None:
            if not isinstance(units, dict):
                errors.append(f"{where}.units must be an object keyed by column name.")
            else:
                for column, unit in units.items():
                    unit_where = f"{where}.units['{column}']"
                    if column not in columns:
                        warnings.append(f"{unit_where}: no matching entry in `columns`.")
                    if not isinstance(unit, dict):
                        errors.append(f"{unit_where} must be an object.")
                        continue
                    kind = unit.get("kind")
                    if kind not in ALLOWED_UNIT_KINDS:
                        errors.append(f"{unit_where}.kind must be one of {sorted(ALLOWED_UNIT_KINDS)}.")
                    if kind == "currency" and not (unit.get("currency_code") or unit.get("symbol")):
                        warnings.append(
                            f"{unit_where}: currency with neither a code nor a symbol — the report "
                            f"will have to say the currency is unknown."
                        )

    relationships = dictionary.get("relationships")
    if relationships is not None:
        if not isinstance(relationships, dict):
            errors.append("`relationships` must be an object with a `foreign_keys` list.")
        else:
            foreign_keys = relationships.get("foreign_keys")
            if not isinstance(foreign_keys, list):
                errors.append("`relationships.foreign_keys` must be a list.")
            elif not foreign_keys:
                warnings.append(
                    "`relationships` is present but empty — omit the key entirely when no "
                    "relationships were found."
                )
            else:
                required = ("child_dataset", "child_column", "parent_dataset", "parent_column")
                for index, fk in enumerate(foreign_keys):
                    fk_where = f"relationships.foreign_keys[{index}]"
                    if not isinstance(fk, dict):
                        errors.append(f"{fk_where} must be an object.")
                        continue
                    for key in required:
                        if not _is_nonempty_str(fk.get(key)):
                            errors.append(f"{fk_where}.{key} is required.")
                    if fk.get("relationship_type") not in ALLOWED_RELATIONSHIP_TYPES:
                        errors.append(
                            f"{fk_where}.relationship_type must be one of "
                            f"{sorted(ALLOWED_RELATIONSHIP_TYPES)}."
                        )
                    if fk.get("cardinality") not in ALLOWED_CARDINALITIES:
                        errors.append(
                            f"{fk_where}.cardinality must be one of {sorted(ALLOWED_CARDINALITIES)}."
                        )
                    if not _is_nonempty_str(fk.get("business_meaning")):
                        warnings.append(f"{fk_where}.business_meaning is empty — say what the join represents.")
                    for dataset_key in ("child_dataset", "parent_dataset"):
                        dataset = fk.get(dataset_key)
                        if isinstance(dataset, str) and files and dataset not in files:
                            errors.append(
                                f"{fk_where}.{dataset_key} points at '{dataset}', which is not in "
                                f"`data_set_files`."
                            )

    if profile:
        errors.extend(_cross_check_profile(files, profile, warnings))

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "file_count": len(files),
        "column_count": sum(len(e.get("columns", {})) for e in files.values() if isinstance(e, dict)),
    }


def _cross_check_profile(
    files: dict[str, Any], profile: dict[str, Any], warnings: list[str]
) -> list[str]:
    """Catch files and columns that don't exist in the actual data."""
    errors: list[str] = []
    actual: dict[str, set[str]] = {}
    for entry in profile.get("files", []):
        actual[entry["source"]] = {c["name"] for c in entry.get("column_profiles", [])}

    for filename, entry in files.items():
        if filename not in actual:
            errors.append(
                f"data_set_files['{filename}'] is not in the profile — the profiled tables are "
                f"{sorted(actual)}."
            )
            continue
        if not isinstance(entry, dict):
            continue
        described = set(entry.get("columns", {}) or {})
        real = actual[filename]

        invented = described - real
        if invented:
            errors.append(
                f"data_set_files['{filename}'] describes column(s) that do not exist: "
                f"{sorted(invented)}."
            )
        missing = real - described
        if missing:
            warnings.append(
                f"data_set_files['{filename}'] leaves {len(missing)} real column(s) undescribed: "
                f"{sorted(missing)[:8]}{'…' if len(missing) > 8 else ''}."
            )

    undocumented = set(actual) - set(files)
    if undocumented:
        warnings.append(f"Profiled tables missing from the dictionary entirely: {sorted(undocumented)}.")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an ib-skill domain dictionary.")
    parser.add_argument("--dict", required=True, help="path to domain_dictionary.json")
    parser.add_argument("--profile", default=None, help="optional profile.json to cross-check against")
    args = parser.parse_args(argv)

    dict_path = Path(args.dict)
    if not dict_path.is_file():
        print(json.dumps({"valid": False, "errors": [f"File not found: {dict_path}"], "warnings": []}, indent=2))
        return 1

    try:
        dictionary = json.loads(dict_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(json.dumps({"valid": False, "errors": [f"Invalid JSON: {exc}"], "warnings": []}, indent=2))
        return 1

    profile = None
    if args.profile:
        profile_path = Path(args.profile)
        if not profile_path.is_file():
            print(json.dumps({"valid": False, "errors": [f"Profile not found: {profile_path}"], "warnings": []}, indent=2))
            return 1
        profile = json.loads(profile_path.read_text(encoding="utf-8"))

    report = validate(dictionary, profile)
    print(json.dumps(report, indent=2))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
