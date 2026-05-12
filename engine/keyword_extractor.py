"""扫描文本中 27 个关键词及其 OCR 变体。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KeywordHit:
    keyword: str  # 标准名
    matched_text: str  # 实际匹配文本
    weight: int
    strength: str  # "强" | "弱" | "中强" | "中"
    category: str


def _split_slash_variants(text: str) -> list[str]:
    """将 'PRS0/Prs0' 拆分为 ['PRS0', 'Prs0']，用于 OR 匹配。"""
    parts = [p.strip() for p in text.split("/") if p.strip()]
    return parts if parts else [text]


def extract_keywords(text: str, keyword_table: list[dict]) -> list[KeywordHit]:
    """大小写不敏感匹配标准名和 ocr_variants，同一关键词只记一次。

    关键词中的 '/' 视为 OR 分隔符（如 'PRS0/Prs0' 匹配 'PRS0' 或 'Prs0'）。
    """
    text_lower = text.lower()
    hits: list[KeywordHit] = []
    seen: set[str] = set()

    for entry in keyword_table:
        keyword = entry["keyword"]
        if keyword in seen:
            continue

        # 构建所有候选匹配文本：标准名 + ocr_variants
        # 对每个候选按 "/" 拆分为子变体
        candidates = [keyword] + entry.get("ocr_variants", [])
        matched = False
        matched_text = keyword

        for candidate in candidates:
            sub_variants = _split_slash_variants(candidate)
            for variant in sub_variants:
                if variant.lower() in text_lower:
                    matched = True
                    matched_text = variant
                    break
            if matched:
                break

        if matched:
            seen.add(keyword)
            hits.append(
                KeywordHit(
                    keyword=keyword,
                    matched_text=matched_text,
                    weight=entry["weight"],
                    strength=entry.get("strength", "中"),
                    category=entry.get("category", ""),
                )
            )

    return hits
