#!/usr/bin/env python3
"""Convert iPhone panic diagnosis Excel files to structured JSON."""

import json
import shutil
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DATA = ROOT / "data"
CASES = DATA / "cases"


def split_semicolon(value):
    """Split a string by semicolons, trim each item, remove empties."""
    if value is None:
        return []
    s = str(value).strip()
    if not s:
        return []
    return [item.strip() for item in s.split(";") if item.strip()]


def to_explicit_bool(value):
    """Convert explicit yes/no values to boolean."""
    if value is None:
        return False
    s = str(value).strip().lower()
    return s in ("是", "yes", "true", "1")


def to_recommendation_bool(value):
    """Convert recommendation-style text to a coarse boolean."""
    if value is None:
        return False
    s = str(value).strip()
    if not s:
        return False
    if s.startswith("不") or s.startswith("否"):
        return False
    return True


def safe_float(value, default=0.0):
    """Safely convert to float."""
    if value is None:
        return default
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_int(value, default=0):
    """Safely convert to int."""
    if value is None:
        return default
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default


def safe_str(value):
    """Convert to string, None becomes empty string."""
    if value is None:
        return ""
    return str(value).strip()


def canonicalize_sensor_key(value):
    """Collapse case-only slash variants such as 'PRS0 / Prs0' to one key."""
    s = safe_str(value)
    if not s:
        return s
    parts = [part.strip() for part in s.split("/") if part and part.strip()]
    if len(parts) >= 2:
        upper_parts = [part.upper() for part in parts]
        if len(set(upper_parts)) == 1:
            return upper_parts[0]
    return s


def sheet_rows(ws, skip_header=True):
    """Iterate rows of a worksheet, optionally skipping header."""
    rows = list(ws.iter_rows(values_only=True))
    if skip_header and rows:
        rows = rows[1:]
    return rows


def write_json(path, data):
    """Write JSON with UTF-8, no ASCII escaping, indent 2."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return len(data) if isinstance(data, list) else 1


# ============================================================
# 1. rules_v2.json — Sheet 0
# ============================================================
def convert_rules():
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[0]
    rules = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        rules.append({
            "rule_id": safe_str(row[0]),
            "status": safe_str(row[1]),
            "priority": safe_str(row[2]),
            "evidence_level": safe_str(row[3]),
            "device_scope": safe_str(row[4]),
            "category": safe_str(row[5]),
            "log_type": safe_str(row[6]),
            "trigger_scene": safe_str(row[7]),
            "rule_name": safe_str(row[8]),
            "keywords_all": split_semicolon(row[9]),
            "keywords_any": split_semicolon(row[10]),
            "keywords_optional": split_semicolon(row[11]),
            "keywords_exclude": split_semicolon(row[12]),
            "user_impression": safe_str(row[13]),
            "primary_suspect": safe_str(row[14]),
            "secondary_suspect": safe_str(row[15]),
            "third_suspect": safe_str(row[16]),
            "exclusion_reason": safe_str(row[17]),
            "user_advice": safe_str(row[18]),
            "technician_advice": safe_str(row[19]),
            "need_backup": to_recommendation_bool(row[20]),
            "can_flash": to_recommendation_bool(row[21]),
            "risk_level": safe_str(row[23]),
            "base_confidence": safe_float(row[24]),
            "base_score": safe_int(row[25]),
            "penalty": safe_int(row[26]),
            "conflict_handling": safe_str(row[27]),
            "auto_questions": split_semicolon(row[28]),
            "source_note": safe_str(row[29]),
            "source_url": safe_str(row[30]),
            "verified_by_repair": to_explicit_bool(row[31]),
            "notes": safe_str(row[32]),
            "version": safe_str(row[33]),
            "date": safe_str(row[34]),
        })
    wb.close()
    return write_json(DATA / "rules_v2.json", rules)


# ============================================================
# 2. keyword_weights.json — Sheet 1
# ============================================================
def convert_keyword_weights():
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[1]
    keywords = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        keywords.append({
            "keyword": safe_str(row[0]),
            "category": safe_str(row[1]),
            "weight": safe_int(row[2]),
            "description": safe_str(row[3]),
            "ocr_variants": split_semicolon(row[4]),
            "strength": safe_str(row[5]),
        })
    wb.close()
    return write_json(DATA / "keyword_weights.json", keywords)


# ============================================================
# 3. sensor_mapping.json — Merge from multiple sources
# ============================================================
def convert_sensor_mapping():
    sensors = {}  # key: (sensor_key, device_scope) → record

    def add_sensor(sensor_key, device_scope, probable_component, secondary_suspect,
                   typical_symptom, repair_sequence, confidence, evidence_level, source, notes=""):
        key = (sensor_key.strip().lower(), device_scope.strip().lower())
        if key not in sensors:
            sensors[key] = {
                "sensor_key": sensor_key,
                "device_scope": device_scope,
                "probable_component": probable_component,
                "secondary_suspect": secondary_suspect,
                "typical_symptom": typical_symptom,
                "repair_sequence": repair_sequence,
                "confidence": confidence,
                "evidence_level": evidence_level,
                "source": source,
                "notes": notes,
            }

    # Source 1: rules_v2.xlsx Sheet 2 (9 columns)
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[2]
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        add_sensor(
            sensor_key=canonicalize_sensor_key(row[0]),
            device_scope=safe_str(row[1]),
            probable_component=safe_str(row[2]),
            secondary_suspect=safe_str(row[3]),
            typical_symptom=safe_str(row[4]),
            repair_sequence=safe_str(row[5]),
            confidence=safe_float(row[6]),
            evidence_level=safe_str(row[7]),
            source="iPhone_panic_diagnosis_rules_v2.xlsx",
            notes=safe_str(row[8]) if len(row) > 8 else "",
        )
    wb.close()

    # Source 2: knowledge_base_120_v2.xlsx Sheet 2 (Sensor对照表, 6 columns)
    wb = load_workbook(DOCS / "iPhone_panic_cases_knowledge_base_120_v2.xlsx", read_only=True)
    ws = wb.worksheets[2]
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        add_sensor(
            sensor_key=canonicalize_sensor_key(row[1]),
            device_scope=safe_str(row[0]),
            probable_component=safe_str(row[2]),
            secondary_suspect="",
            typical_symptom="",
            repair_sequence="",
            confidence=0.0,
            evidence_level="",
            source="iPhone_panic_cases_knowledge_base_120_v2.xlsx",
            notes=safe_str(row[4]) if len(row) > 4 else "",
        )
    wb.close()

    # Source 3: iPhone11_15_500_v4.xlsx Sheet 3 (Sensor对照表, 5 columns)
    wb = load_workbook(DOCS / "iPhone11_15_panic_cases_500_v4.xlsx", read_only=True)
    ws = wb.worksheets[3]
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        add_sensor(
            sensor_key=canonicalize_sensor_key(row[1]),
            device_scope=safe_str(row[0]),
            probable_component=safe_str(row[2]),
            secondary_suspect="",
            typical_symptom="",
            repair_sequence="",
            confidence=0.0,
            evidence_level=safe_str(row[3]) if len(row) > 3 else "",
            source="iPhone11_15_panic_cases_500_v4.xlsx",
            notes=safe_str(row[4]) if len(row) > 4 else "",
        )
    wb.close()

    # Source 4: iPhone_XS_XR_SE_100_v5.xlsx Sheet 3 (Sensor对照表, 6 columns)
    wb = load_workbook(DOCS / "iPhone_XS_XR_SE_panic_cases_100_v5.xlsx", read_only=True)
    ws = wb.worksheets[3]
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        add_sensor(
            sensor_key=canonicalize_sensor_key(row[0]),
            device_scope=safe_str(row[1]) if len(row) > 1 else "",
            probable_component=safe_str(row[3]) if len(row) > 3 else "",
            secondary_suspect="",
            typical_symptom=safe_str(row[2]) if len(row) > 2 else "",
            repair_sequence="",
            confidence=0.0,
            evidence_level=safe_str(row[4]) if len(row) > 4 else "",
            source="iPhone_XS_XR_SE_panic_cases_100_v5.xlsx",
            notes=safe_str(row[5]) if len(row) > 5 else "",
        )
    wb.close()

    # Source 5: iPhone8_X_100_v6.xlsx Sheet 3 (Sensor对照表, 6 columns)
    wb = load_workbook(DOCS / "iPhone8_X_panic_cases_100_v6.xlsx", read_only=True)
    ws = wb.worksheets[3]
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        add_sensor(
            sensor_key=canonicalize_sensor_key(row[0]),
            device_scope=safe_str(row[1]) if len(row) > 1 else "",
            probable_component=safe_str(row[2]) if len(row) > 2 else "",
            secondary_suspect="",
            typical_symptom="",
            repair_sequence=safe_str(row[3]) if len(row) > 3 else "",
            confidence=0.0,
            evidence_level=safe_str(row[4]) if len(row) > 4 else "",
            source="iPhone8_X_panic_cases_100_v6.xlsx",
            notes=safe_str(row[5]) if len(row) > 5 else "",
        )
    wb.close()

    result = list(sensors.values())
    return write_json(DATA / "sensor_mapping.json", result)


# ============================================================
# 4. conflict_rules.json — Sheet 4 (8 rules, 6 columns)
# ============================================================
def convert_conflict_rules():
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[4]
    rules = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        rules.append({
            "conflict_id": safe_str(row[0]),
            "conflict_condition": safe_str(row[1]),
            "high_priority_rule": safe_str(row[2]),
            "low_priority_rule": safe_str(row[3]),
            "description": safe_str(row[4]),
            "handling_strategy": safe_str(row[5]),
        })
    wb.close()
    return write_json(DATA / "conflict_rules.json", rules)


# ============================================================
# 5. questionnaire.json — Sheet 5 (10 questions, 5 columns)
# ============================================================
def convert_questionnaire():
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[5]
    questions = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        questions.append({
            "question_id": safe_str(row[0]),
            "applicable_scope": safe_str(row[1]),
            "question_text": safe_str(row[2]),
            "impact_reasoning": safe_str(row[3]),
            "is_required": to_explicit_bool(row[4]),
        })
    wb.close()
    return write_json(DATA / "questionnaire.json", questions)


# ============================================================
# 6. device_models.json — Sheet 3 (9 models, 5 columns)
# ============================================================
def convert_device_models():
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[3]
    models = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        models.append({
            "device_scope": safe_str(row[0]),
            "product_identifier": safe_str(row[1]),
            "focus_modules": safe_str(row[2]),
            "legacy_common_faults": safe_str(row[3]),
            "v2_notes": safe_str(row[4]),
        })
    wb.close()
    return write_json(DATA / "device_models.json", models)


# ============================================================
# 7. confidence_model.json — Sheet 6 (10 rules, 3 columns)
# ============================================================
def convert_confidence_model():
    wb = load_workbook(DOCS / "iPhone_panic_diagnosis_rules_v2.xlsx", read_only=True)
    ws = wb.worksheets[6]
    model = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        model.append({
            "factor": safe_str(row[0]),
            "adjustment": safe_str(row[1]),
            "description": safe_str(row[2]),
        })
    wb.close()
    return write_json(DATA / "confidence_model.json", model)


# ============================================================
# 8. report_templates.json — Direct copy
# ============================================================
def copy_report_templates():
    src = DOCS / "iPhone_panic_report_templates_v2.json"
    dst = DATA / "report_templates.json"
    shutil.copy2(src, dst)
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)
    count = len(data) if isinstance(data, list) else 1
    print(f"  report_templates.json: {count} records (copied)")
    return count


# ============================================================
# 9. Cases — 5 case files
# ============================================================
def convert_case_file(src_file, dst_name, field_map):
    """Convert a case xlsx to JSON using field_map: list of (json_key, col_index)."""
    wb = load_workbook(DOCS / src_file, read_only=True)
    ws = wb.worksheets[0]
    cases = []
    for row in sheet_rows(ws):
        if not row or row[0] is None:
            continue
        record = {}
        for key, idx in field_map:
            if idx < len(row):
                record[key] = safe_str(row[idx])
            else:
                record[key] = ""
        cases.append(record)
    wb.close()
    return write_json(CASES / dst_name, cases)


def convert_all_cases():
    total = 0

    # knowledge_base_120 — we skip this as it's not in the 5 output files spec
    # The prompt says 5 case files, knowledge_base_120 is used for sensor merge only

    # iPhone 11-15 (500 cases) — 12 columns
    n = convert_case_file(
        "iPhone11_15_panic_cases_500_v4.xlsx",
        "iphone11_15.json",
        [
            ("case_id", 0), ("series", 1), ("model", 2), ("product_id", 3),
            ("panic_keywords", 4), ("user_impression", 5), ("diagnosis_result", 6),
            ("root_cause", 7), ("troubleshooting_steps", 8), ("user_advice", 9),
            ("technician_advice", 10), ("confidence", 11),
        ],
    )
    print(f"  iphone11_15.json: {n} records")
    total += n

    # iPhone 16 Plus (100 cases) — 11 columns
    n = convert_case_file(
        "iPhone16_plus_panic_cases_100_v3.xlsx",
        "iphone16_plus.json",
        [
            ("case_id", 0), ("device_model", 1), ("model", 2), ("product_id", 3),
            ("system_version", 4), ("user_impression", 5), ("panic_keywords", 6),
            ("matched_keywords", 7), ("trigger_scene", 8), ("diagnosis_result", 9),
            ("confidence", 10),
        ],
    )
    print(f"  iphone16_plus.json: {n} records")
    total += n

    # iPhone XS/XR/SE (100 cases) — 12 columns
    n = convert_case_file(
        "iPhone_XS_XR_SE_panic_cases_100_v5.xlsx",
        "iphone_xs_xr_se.json",
        [
            ("case_id", 0), ("series", 1), ("device_model", 2), ("product_id", 3),
            ("failure_type", 4), ("symptom_description", 5), ("matched_keywords", 6),
            ("panic_log_excerpt", 7), ("user_impression", 8), ("diagnosis_result", 9),
            ("root_cause", 10), ("troubleshooting_steps", 11),
        ],
    )
    print(f"  iphone_xs_xr_se.json: {n} records")
    total += n

    # iPhone 8/X (100 cases) — 12 columns
    n = convert_case_file(
        "iPhone8_X_panic_cases_100_v6.xlsx",
        "iphone8_x.json",
        [
            ("case_id", 0), ("series", 1), ("product_id", 2), ("symptom_description", 3),
            ("panic_keywords", 4), ("user_impression", 5), ("diagnosis_result", 6),
            ("root_cause", 7), ("troubleshooting_steps", 8), ("user_advice", 9),
            ("technician_advice", 10), ("confidence", 11),
        ],
    )
    print(f"  iphone8_x.json: {n} records")
    total += n

    # iPhone 7 and below (100 cases) — 12 columns
    n = convert_case_file(
        "iPhone7_and_below_panic_cases_100_v7.xlsx",
        "iphone7_below.json",
        [
            ("case_id", 0), ("series", 1), ("device_model", 2), ("product_id", 3),
            ("symptom_description", 4), ("user_impression", 5), ("panic_keywords", 6),
            ("diagnosis_result", 7), ("root_cause", 8), ("troubleshooting_steps", 9),
            ("user_advice", 10), ("technician_advice", 11),
        ],
    )
    print(f"  iphone7_below.json: {n} records")
    total += n

    return total


# ============================================================
# Main
# ============================================================
def main():
    DATA.mkdir(exist_ok=True)
    CASES.mkdir(parents=True, exist_ok=True)

    print("=" * 50)
    print("iPhone Panic Log - Excel to JSON Conversion")
    print("=" * 50)

    print("\n[1/9] Converting rules_v2.json ...")
    n = convert_rules()
    print(f"  rules_v2.json: {n} records")

    print("\n[2/9] Converting keyword_weights.json ...")
    n = convert_keyword_weights()
    print(f"  keyword_weights.json: {n} records")

    print("\n[3/9] Converting sensor_mapping.json (merging 5 sources) ...")
    n = convert_sensor_mapping()
    print(f"  sensor_mapping.json: {n} records")

    print("\n[4/9] Converting conflict_rules.json ...")
    n = convert_conflict_rules()
    print(f"  conflict_rules.json: {n} records")

    print("\n[5/9] Converting questionnaire.json ...")
    n = convert_questionnaire()
    print(f"  questionnaire.json: {n} records")

    print("\n[6/9] Converting device_models.json ...")
    n = convert_device_models()
    print(f"  device_models.json: {n} records")

    print("\n[7/9] Converting confidence_model.json ...")
    n = convert_confidence_model()
    print(f"  confidence_model.json: {n} records")

    print("\n[8/9] Copying report_templates.json ...")
    copy_report_templates()

    print("\n[9/9] Converting case files ...")
    n = convert_all_cases()

    print("\n" + "=" * 50)
    print("Conversion complete!")
    print("=" * 50)

    # Final validation
    print("\nValidation:")
    ok = True
    for fname, expected_min in [
        ("rules_v2.json", 119),
        ("keyword_weights.json", 26),
        ("sensor_mapping.json", 50),
        ("conflict_rules.json", 8),
        ("questionnaire.json", 10),
        ("device_models.json", 9),
        ("confidence_model.json", 10),
    ]:
        path = DATA / fname
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        count = len(data)
        status = "OK" if count >= expected_min else "FAIL"
        if status == "FAIL":
            ok = False
        print(f"  {fname}: {count} records (expected >= {expected_min}) [{status}]")

    for fname, expected in [
        ("iphone11_15.json", 500),
        ("iphone16_plus.json", 100),
        ("iphone_xs_xr_se.json", 100),
        ("iphone8_x.json", 100),
        ("iphone7_below.json", 100),
    ]:
        path = CASES / fname
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        count = len(data)
        status = "OK" if count >= expected else "FAIL"
        if status == "FAIL":
            ok = False
        print(f"  cases/{fname}: {count} records (expected >= {expected}) [{status}]")

    if ok:
        print("\nAll validations PASSED!")
    else:
        print("\nSome validations FAILED!")


if __name__ == "__main__":
    main()
