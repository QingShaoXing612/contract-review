"""统一置信度与强制人工复核机制（Section 0.3）。

全流程共用一套 confidence（0~1），命中任一硬条件即标 need_human_review=true。
"""

from __future__ import annotations

from .models import Clause, ReviewFinding

# ── 硬条件判断 ──────────────────────────────────────────────────────────────


def should_force_human_review(
    *,
    is_ocr: bool = False,
    type_confidence: float | None = None,
    confidence_threshold: float = 0.7,
    retrieval_hit_count: int | None = None,
    hallucination_detected: bool = False,
    rule_llm_conflict: bool = False,
) -> tuple[bool, str]:
    """检查是否命中必须人工复核的硬条件。

    Returns:
        (need_human_review, reason)
    """
    reasons: list[str] = []

    if is_ocr:
        reasons.append("输入为 OCR 文档")

    if type_confidence is not None and type_confidence < confidence_threshold:
        reasons.append(f"合同分类置信度 ({type_confidence:.2f}) 低于阈值 ({confidence_threshold})")

    if retrieval_hit_count is not None and retrieval_hit_count == 0:
        reasons.append("法规检索零命中")

    if hallucination_detected:
        reasons.append("LLM 引用法条编号未通过防幻觉校验")

    if rule_llm_conflict:
        reasons.append("规则引擎与 LLM 结论冲突")

    if reasons:
        return True, "; ".join(reasons)
    return False, ""


# ── OCR 降权 ────────────────────────────────────────────────────────────────


OCR_CONFIDENCE_MULTIPLIER = 0.8


def apply_ocr_penalty(clause: Clause) -> Clause:
    """对 OCR 来源的条款应用置信度降权（Section 0.4）。"""
    clause.confidence *= OCR_CONFIDENCE_MULTIPLIER
    clause.need_human_review = True
    return clause


def apply_ocr_penalty_finding(finding: ReviewFinding) -> ReviewFinding:
    """OCR 文档的审查结论一律标人工复核。"""
    finding.confidence *= OCR_CONFIDENCE_MULTIPLIER
    finding.need_human_review = True
    return finding
