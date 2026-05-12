#!/usr/bin/env python3
"""QA validation for generated iPhone panic JSON assets."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DATA = ROOT / "data"
CASES = DATA / "cases"

FAILURES: list[str] = []
WARNINGS: list[str] = []


def fail(message: str) -> None:
    FAILURES.append(message)


def warn(message: str) -> None:
    WARNINGS.append(message)


def check(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def split_semicolon(value) -> list[str]:
    if value is None:
        return []
    text = str(value).strip()
    if not text:
        return []
    return [item.strip() for item in text.split(";") if item.strip()]


def to_explicit_bool(value) -> bool:
    if value is None:
        return False
    return str(value).strip().lower() in {"是", "yes", "true", "1"}


def to_recommendation_bool(value) -> bool:
    if value is None:
        return False
    text = str(value).strip()
    if not text:
        return False
    if text.startswith("不") or text.startswith("否"):
        return False
    return True


def canonicalize_sensor_key(value) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        return ""
    parts = [part.strip() for part in text.split("/") if part and part.strip()]
    if len(parts) >= 2:
        upper_parts = [part.upper() for part in parts]
        if len(set(upper_parts)) == 1:
            return upper_parts[0]
    return text


def validate_basic_files() -> dict[str, object]:
    data_map: dict[str, object] = {}
    json_files = sorted(DATA.rglob("*.json"))
    check(len(json_files) == 13, f"Expected 13 JSON files under data/, found {len(json_files)}")

    for path in json_files:
        rel = path.relative_to(ROOT).as_posix()
        check(path.stat().st_size > 0, f"{rel} is empty")
        raw = path.read_text(encoding="utf-8")
        check("\\u" not in raw, f"{rel} contains escaped unicode sequences")
        obj = json.loads(raw)
        data_map[rel] = obj
        if isinstance(obj, list):
            check(len(obj) > 0, f"{rel} has an empty top-level array")
        elif isinstance(obj, dict):
            check(len(obj) > 0, f"{rel} has an empty top-level object")
        else:
            fail(f"{rel} has unsupported top-level type {type(obj).__name__}")

    return data_map


def validate_rules(rules: list[dict]) -> None:
    required_fields = {
        "rule_id",
        "status",
        "priority",
        "evidence_level",
        "device_scope",
        "category",
        "log_type",
        "trigger_scene",
        "rule_name",
        "keywords_all",
        "keywords_any",
        "keywords_optional",
        "keywords_exclude",
        "user_impression",
        "primary_suspect",
        "secondary_suspect",
        "third_suspect",
        "exclusion_reason",
        "user_advice",
        "technician_advice",
        "need_backup",
        "can_flash",
        "risk_level",
        "base_confidence",
        "base_score",
        "penalty",
        "conflict_handling",
        "auto_questions",
        "source_note",
        "source_url",
        "verified_by_repair",
        "notes",
        "version",
        "date",
    }

    check(len(rules) == 119, f"rules_v2.json count mismatch: expected 119, found {len(rules)}")
    for index, rule in enumerate(rules):
        keys = set(rule.keys())
        check(
            keys == required_fields,
            f"rules_v2.json record {index} fields mismatch: missing={sorted(required_fields - keys)} extra={sorted(keys - required_fields)}",
        )
        for field in ("keywords_all", "keywords_any", "keywords_optional", "keywords_exclude", "auto_questions"):
            check(isinstance(rule[field], list), f"rules_v2.json record {index} field {field} is not a list")
        check(isinstance(rule["base_confidence"], (int, float)), f"rules_v2.json record {index} base_confidence is not numeric")
        check(0 <= float(rule["base_confidence"]) <= 1, f"rules_v2.json record {index} base_confidence out of range")
        check(isinstance(rule["base_score"], int), f"rules_v2.json record {index} base_score is not an int")
        check(isinstance(rule["need_backup"], bool), f"rules_v2.json record {index} need_backup is not boolean")
        check(isinstance(rule["can_flash"], bool), f"rules_v2.json record {index} can_flash is not boolean")
        check(isinstance(rule["verified_by_repair"], bool), f"rules_v2.json record {index} verified_by_repair is not boolean")
        check("None" not in json.dumps(rule, ensure_ascii=False), f"rules_v2.json record {index} contains the string 'None'")

    check(len({rule["rule_id"] for rule in rules}) == len(rules), "rules_v2.json contains duplicate rule_id values")
    for rule in rules:
        check(re.fullmatch(r"V2-R\d{4}", rule["rule_id"]) is not None, f"Invalid rule_id format: {rule['rule_id']}")
    check(set(rule["status"] for rule in rules) <= {"Active", "Inactive"}, "rules_v2.json contains invalid status values")
    check(set(rule["priority"] for rule in rules) <= {"P0", "P1", "P2", "P3"}, "rules_v2.json contains invalid priority values")
    check(Counter(rule["priority"] for rule in rules) == Counter({"P0": 8, "P1": 43, "P2": 62, "P3": 6}), "rules_v2.json priority distribution mismatch")
    check(set(rule["evidence_level"] for rule in rules) <= {"A", "B", "C", "D"}, "rules_v2.json contains invalid evidence_level values")


def validate_keyword_weights(keyword_weights: list[dict]) -> None:
    required_fields = {"keyword", "category", "weight", "description", "ocr_variants", "strength"}
    check(len(keyword_weights) == 26, f"keyword_weights.json count mismatch: expected 26, found {len(keyword_weights)}")
    check(len({item["keyword"] for item in keyword_weights}) == len(keyword_weights), "keyword_weights.json contains duplicate keywords")

    for index, item in enumerate(keyword_weights):
        check(set(item.keys()) == required_fields, f"keyword_weights.json record {index} fields mismatch")
        check(isinstance(item["weight"], int), f"keyword_weights.json record {index} weight is not an int")
        check(0 <= item["weight"] <= 100, f"keyword_weights.json record {index} weight out of range")
        check(isinstance(item["ocr_variants"], list), f"keyword_weights.json record {index} ocr_variants is not a list")

    by_keyword = {item["keyword"]: item for item in keyword_weights}
    thermal = by_keyword.get("thermalmonitord")
    check(thermal is not None, "keyword_weights.json is missing thermalmonitord")
    if thermal is not None:
        check(thermal["weight"] == 85, "thermalmonitord weight should be 85")
        check(thermal["strength"] == "强", "thermalmonitord strength should be 强")
        check("therrnalmonitord" in thermal["ocr_variants"], "thermalmonitord ocr_variants should include therrnalmonitord")

    jetsam = by_keyword.get("JetsamEvent")
    check(jetsam is not None, "keyword_weights.json is missing JetsamEvent")
    if jetsam is not None:
        check(jetsam["weight"] == 35, "JetsamEvent weight should be 35")
        check(jetsam["strength"] == "弱", "JetsamEvent strength should be 弱")


def validate_sensor_mapping(sensor_mapping: list[dict]) -> None:
    check(len(sensor_mapping) >= 50, f"sensor_mapping.json count should be at least 50, found {len(sensor_mapping)}")
    serialized = {json.dumps(item, ensure_ascii=False, sort_keys=True) for item in sensor_mapping}
    check(len(serialized) == len(sensor_mapping), "sensor_mapping.json contains exact duplicate records")

    prs0_matches = [
        item for item in sensor_mapping
        if str(item.get("sensor_key", "")).upper() == "PRS0"
        and float(item.get("confidence", 0) or 0) >= 0.88
        and item.get("evidence_level") == "A"
    ]
    check(bool(prs0_matches), "sensor_mapping.json is missing a PRS0 record with confidence >= 0.88 and evidence_level A")

    mic1_matches = [
        item for item in sensor_mapping
        if str(item.get("sensor_key", "")).lower() == "mic1"
        and any(token in str(item.get("probable_component", "")) for token in ("麦", "尾插"))
    ]
    check(bool(mic1_matches), "sensor_mapping.json is missing a mic1 record pointing to a microphone or charging flex component")


def validate_small_tables(data_map: dict[str, object]) -> None:
    conflicts = data_map["data/conflict_rules.json"]
    questions = data_map["data/questionnaire.json"]
    devices = data_map["data/device_models.json"]
    confidence_model = data_map["data/confidence_model.json"]

    check(len(conflicts) == 8, f"conflict_rules.json count mismatch: expected 8, found {len(conflicts)}")
    check([item["conflict_id"] for item in conflicts] == [f"C{i:03d}" for i in range(1, 9)], "conflict_rules.json IDs should run from C001 to C008")

    check(len(questions) == 10, f"questionnaire.json count mismatch: expected 10, found {len(questions)}")
    check([item["question_id"] for item in questions] == [f"Q{i:03d}" for i in range(1, 11)], "questionnaire.json IDs should run from Q001 to Q010")

    check(len(devices) == 9, f"device_models.json count mismatch: expected 9, found {len(devices)}")
    scopes = [item["device_scope"] for item in devices]
    for expected in ("16", "15", "14", "13", "12", "11", "XS", "X", "7"):
        check(any(expected in scope for scope in scopes), f"device_models.json is missing model coverage for {expected}")

    check(len(confidence_model) == 10, f"confidence_model.json count mismatch: expected 10, found {len(confidence_model)}")


def validate_report_templates(data_map: dict[str, object]) -> None:
    generated = data_map["data/report_templates.json"]
    source = load_json(DOCS / "iPhone_panic_report_templates_v2.json")
    check(generated == source, "report_templates.json does not exactly match docs/iPhone_panic_report_templates_v2.json")
    check("templates" in generated and "category_templates" in generated, "report_templates.json is missing required top-level keys")
    check(len(generated.get("templates", {})) >= 6, "report_templates.json should include at least 6 template keys")


def validate_cases(data_map: dict[str, object]) -> None:
    expected_counts = {
        "data/cases/iphone11_15.json": 500,
        "data/cases/iphone16_plus.json": 100,
        "data/cases/iphone_xs_xr_se.json": 100,
        "data/cases/iphone8_x.json": 100,
        "data/cases/iphone7_below.json": 100,
    }
    actual_case_files = sorted(path.relative_to(ROOT).as_posix() for path in CASES.glob("*.json"))
    check(len(actual_case_files) == 5, f"Expected 5 case JSON files, found {len(actual_case_files)}")
    total = 0
    for rel, expected in expected_counts.items():
        records = data_map[rel]
        count = len(records)
        total += count
        check(count == expected, f"{rel} count mismatch: expected {expected}, found {count}")
    check(total == 900, f"Case file total mismatch: expected 900, found {total}")


def expected_rule_record_from_excel(row) -> dict:
    return {
        "rule_id": "" if row[0] is None else str(row[0]).strip(),
        "status": "" if row[1] is None else str(row[1]).strip(),
        "priority": "" if row[2] is None else str(row[2]).strip(),
        "evidence_level": "" if row[3] is None else str(row[3]).strip(),
        "device_scope": "" if row[4] is None else str(row[4]).strip(),
        "category": "" if row[5] is None else str(row[5]).strip(),
        "log_type": "" if row[6] is None else str(row[6]).strip(),
        "trigger_scene": "" if row[7] is None else str(row[7]).strip(),
        "rule_name": "" if row[8] is None else str(row[8]).strip(),
        "keywords_all": split_semicolon(row[9]),
        "keywords_any": split_semicolon(row[10]),
        "keywords_optional": split_semicolon(row[11]),
        "keywords_exclude": split_semicolon(row[12]),
        "user_impression": "" if row[13] is None else str(row[13]).strip(),
        "primary_suspect": "" if row[14] is None else str(row[14]).strip(),
        "secondary_suspect": "" if row[15] is None else str(row[15]).strip(),
        "third_suspect": "" if row[16] is None else str(row[16]).strip(),
        "exclusion_reason": "" if row[17] is None else str(row[17]).strip(),
        "user_advice": "" if row[18] is None else str(row[18]).strip(),
        "technician_advice": "" if row[19] is None else str(row[19]).strip(),
        "need_backup": to_recommendation_bool(row[20]),
        "can_flash": to_recommendation_bool(row[21]),
        "risk_level": "" if row[23] is None else str(row[23]).strip(),
        "base_confidence": 0.0 if row[24] is None else float(row[24]),
        "base_score": 0 if row[25] is None else int(float(row[25])),
        "penalty": 0 if row[26] is None else int(float(row[26])),
        "conflict_handling": "" if row[27] is None else str(row[27]).strip(),
        "auto_questions": split_semicolon(row[28]),
        "source_note": "" if row[29] is None else str(row[29]).strip(),
        "source_url": "" if row[30] is None else str(row[30]).strip(),
        "verified_by_repair": to_explicit_bool(row[31]),
        "notes": "" if row[32] is None else str(row[32]).strip(),
        "version": "" if row[33] is None else str(row[33]).strip(),
        "date": "" if row[34] is None else str(row[34]).strip(),
    }


def validate_excel_sampling(rules: list[dict]) -> None:
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[0]
    rows = [row for row in ws.iter_rows(values_only=True)][1:]
    rule_map = {rule["rule_id"]: rule for rule in rules}
    sample_rows = rows[:5]

    for row in sample_rows:
        expected = expected_rule_record_from_excel(row)
        actual = rule_map.get(expected["rule_id"])
        check(actual is not None, f"Sample check missing rule_id {expected['rule_id']}")
        if actual is None:
            continue
        for field, expected_value in expected.items():
            if actual[field] != expected_value:
                fail(
                    f"Sample check mismatch for {expected['rule_id']} field {field}: "
                    f"expected {expected_value!r}, found {actual[field]!r}"
                )
    wb.close()


def review_converter_script() -> None:
    script = (ROOT / "scripts" / "convert_excel_to_json.py").read_text(encoding="utf-8")
    check("worksheets[0]" in script, "convert_excel_to_json.py should use sheet indexes instead of sheet names")
    check("split_semicolon" in script, "convert_excel_to_json.py should centralize semicolon splitting")
    if "to_recommendation_bool" not in script or "to_explicit_bool" not in script:
        fail("convert_excel_to_json.py is missing dedicated boolean conversion helpers")
    if "if not row or row[0] is None:" not in script:
        fail("convert_excel_to_json.py should guard against empty rows")
    if "safe_float" not in script or "safe_int" not in script:
        fail("convert_excel_to_json.py should use safe numeric conversions")


def main() -> int:
    data_map = validate_basic_files()
    rules = data_map["data/rules_v2.json"]
    keyword_weights = data_map["data/keyword_weights.json"]
    sensor_mapping = data_map["data/sensor_mapping.json"]

    validate_rules(rules)
    validate_keyword_weights(keyword_weights)
    validate_sensor_mapping(sensor_mapping)
    validate_small_tables(data_map)
    validate_report_templates(data_map)
    validate_cases(data_map)
    validate_excel_sampling(rules)
    review_converter_script()

    print("## QA Data Validation")
    print(f"Failures: {len(FAILURES)}")
    print(f"Warnings: {len(WARNINGS)}")
    if FAILURES:
        print("\nFAIL")
        for item in FAILURES:
            print(f"- {item}")
    else:
        print("\nPASS")

    if WARNINGS:
        print("\nWarnings")
        for item in WARNINGS:
            print(f"- {item}")

    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
