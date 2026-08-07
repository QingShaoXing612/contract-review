"""风险报告生成（Section 9）。汇总所有审查结果，生成 ContractReviewReport。"""

from __future__ import annotations

import logging

from ..core.models import (
    ContractMeta,
    ContractReviewReport,
    DocumentMeta,
    GlobalIssue,
    ReviewFinding,
)

logger = logging.getLogger(__name__)


def generate_report(
    contract_meta: ContractMeta,
    document_meta: DocumentMeta,
    findings: list[ReviewFinding],
    global_issues: list[GlobalIssue],
    *,
    include_summary: bool = True,
    hallucination_detected: bool = False,
    rule_llm_conflict: bool = False,
) -> ContractReviewReport:
    """汇总生成合同审查报告。

    Args:
        contract_meta: Section 2 产出
        document_meta: Section 1 产出
        findings: Section 7 合规检查发现（含 LLM 审查结果）
        global_issues: Section 8 一致性问题
        hallucination_detected: LLM 引用法条未通过知识库验证
        rule_llm_conflict: 规则引擎与 LLM 结论存在矛盾

    Returns:
        ContractReviewReport 含加权扣分总分
    """
    # 加权扣分：致命 -30，高风险 -10，提示 -2
    score = 100.0
    severity_weights = {"致命": 30, "高风险": 10, "提示": 2}

    for f in findings:
        weight = severity_weights.get(str(f.risk_level.value), 0)
        score -= weight

    for gi in global_issues:
        weight = severity_weights.get(str(gi.risk_level.value), 10)
        score -= weight

    score = max(0.0, score)

    # 生成摘要
    summary = ""
    if include_summary:
        fatal = sum(1 for f in findings if str(f.risk_level.value) == "致命")
        fatal += sum(1 for gi in global_issues if str(gi.risk_level.value) == "致命")
        high = sum(1 for f in findings if str(f.risk_level.value) == "高风险")
        high += sum(1 for gi in global_issues if str(gi.risk_level.value) == "高风险")
        need_review = sum(1 for f in findings if f.need_human_review)
        need_review += sum(1 for gi in global_issues if gi.risk_level.value in ("致命", "高风险"))

        parts = [f"合同类型：{contract_meta.contract_type}"]
        if fatal:
            parts.append(f"致命问题 {fatal} 项")
        if high:
            parts.append(f"高风险问题 {high} 项")
        parts.append(f"综合评分 {score:.0f}/100")
        if need_review:
            parts.append(f"需人工复核 {need_review} 项")
        if hallucination_detected:
            parts.append("⚠ LLM 引用法条未通过验证")
        if rule_llm_conflict:
            parts.append("⚠ 规则引擎与LLM结论矛盾")
        summary = "；".join(parts)

    logger.info("报告生成: score=%.0f findings=%d global=%d", score, len(findings), len(global_issues))

    return ContractReviewReport(
        contract_meta=contract_meta,
        document_meta=document_meta,
        findings=findings,
        global_issues=global_issues,
        score=round(score, 1),
        summary=summary,
    )
