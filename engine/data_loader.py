"""加载并缓存 data/ 目录下所有 JSON 数据文件。"""

from __future__ import annotations

import json
from pathlib import Path


class DataLoader:
    def __init__(self, data_dir: str = "data/"):
        self._data_dir = Path(data_dir)
        self._cache: dict[str, object] = {}

    def _load(self, filename: str) -> object:
        if filename not in self._cache:
            path = self._data_dir / filename
            with open(path, "r", encoding="utf-8") as f:
                self._cache[filename] = json.load(f)
        return self._cache[filename]

    def get_rules(self) -> list[dict]:
        rules = self._load("rules_v2.json")  # type: ignore[assignment]
        normalized: list[dict] = []
        for rule in rules:
            normalized_rule = dict(rule)
            normalized_rule.setdefault("original_category", rule.get("category", ""))
            if rule.get("trigger_scene"):
                normalized_rule["category"] = rule["trigger_scene"]
            if rule.get("rule_name"):
                normalized_rule.setdefault("subcategory", rule["rule_name"])
            normalized.append(normalized_rule)
        return normalized

    def get_keywords(self) -> list[dict]:
        return self._load("keyword_weights.json")  # type: ignore[return-value]

    def get_sensors(self) -> list[dict]:
        return self._load("sensor_mapping.json")  # type: ignore[return-value]

    def get_conflicts(self) -> list[dict]:
        return self._load("conflict_rules.json")  # type: ignore[return-value]

    def get_questions(self) -> list[dict]:
        return self._load("questionnaire.json")  # type: ignore[return-value]

    def get_device_models(self) -> list[dict]:
        return self._load("device_models.json")  # type: ignore[return-value]

    def get_confidence_model(self) -> list[dict]:
        return self._load("confidence_model.json")  # type: ignore[return-value]

    def get_templates(self) -> dict:
        return self._load("report_templates.json")  # type: ignore[return-value]
