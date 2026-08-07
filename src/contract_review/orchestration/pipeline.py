"""全流程管线编排（Section 12）。串联 S1-S9，后续接 LangGraph。"""

from __future__ import annotations
import logging
from pathlib import Path

from ..core.models import Stance

logger = logging.getLogger(__name__)


def run_pipeline(
    file_path: str | Path,
    *,
    stance: Stance | str = Stance.NEUTRAL,
    use_llm: bool = False,
) -> dict:
    """运行完整合同审查管线（S1→S9）。

    Args:
        file_path: 合同文件路径
        stance: 审查立场（甲方 / 乙方 / 中立），贯穿全流程
        use_llm: 是否启用 LLM 增强（分类兜底 + 条款抽取）

    后续将迁移到 LangGraph 状态图。
    """
    if isinstance(stance, str):
        stance = Stance(stance)

    from ..importing import parse_contract
    from ..classification import classify_contract
    from ..desensitization import desensitize, apply_desensitization
    from ..chunking import chunk_contract
    from ..parsing import validate_clauses, parse_clauses
    from ..retrieval import retrieve
    from ..compliance import run_rules, check_essential_clauses
    from ..consistency import analyze_consistency
    from ..reporting import generate_report

    # S1: 导入
    import_result = parse_contract(file_path, stance=stance)
    # S2: 分类（use_llm 启用 LLM 兜底）
    contract_meta = classify_contract(import_result, use_llm=use_llm)
    # S3: 脱敏
    dm = desensitize(import_result, contract_meta=contract_meta)
    # S4: 切块
    clauses = chunk_contract(import_result, contract_meta=contract_meta)
    # S5: 交叉验证 + LLM 条款抽取
    xv_results = validate_clauses(clauses, contract_meta=contract_meta)
    extraction_results = parse_clauses(clauses, contract_meta=contract_meta, use_llm=use_llm)
    # S6: 检索（仅对前 3 个非 PREAMBLE 条款）
    retrieval_results = []
    for c in clauses:
        if c.clause_id != "PREAMBLE":
            retrieval_results.append(retrieve(c, contract_type=contract_meta.contract_type))
    # S7: 合规 + 必备条款 + LLM 双轨
    findings = run_rules(clauses, contract_meta=contract_meta, stance=stance)
    findings += check_essential_clauses(clauses, contract_meta)
    llm_findings: list[ReviewFinding] = []
    conflict_report = None
    if use_llm:
        from ..compliance import run_llm_review, check_hallucination, detect_conflicts
        try:
            llm_findings = run_llm_review(clauses, contract_meta=contract_meta, stance=stance)
            if llm_findings:
                llm_findings = check_hallucination(llm_findings)
                conflict_report = detect_conflicts(findings, llm_findings)
                # 合并：规则 + LLM 去重后的全量 findings
                findings = conflict_report.merged_findings
                logger.info(
                    "LLM 双轨完成: rule=%d llm=%d agreement=%d conflict=%s",
                    conflict_report.rule_findings_count,
                    conflict_report.llm_findings_count,
                    conflict_report.agreements,
                    conflict_report.has_conflict,
                )
        except Exception as exc:
            logger.warning("LLM 审查失败，继续使用规则引擎结果: %s", exc)
    # S8: 一致性
    global_issues = analyze_consistency(clauses, contract_meta=contract_meta)
    # S9: 报告（含 LLM 双轨标记）
    hallucination_flag = False
    if use_llm and llm_findings:
        from ..compliance import has_hallucination
        hallucination_flag = has_hallucination(llm_findings)
    rule_llm_conflict_flag = conflict_report.has_conflict if conflict_report else False
    report = generate_report(
        contract_meta, import_result.meta, findings, global_issues,
        hallucination_detected=hallucination_flag,
        rule_llm_conflict=rule_llm_conflict_flag,
    )

    logger.info(
        "全流程完成: %s → score=%.0f llm=%s",
        file_path, report.score, use_llm,
    )

    return {
        "import_result": import_result,
        "contract_meta": contract_meta,
        "desensitize_map": dm,
        "clauses": clauses,
        "cross_validations": xv_results,
        "extraction_results": extraction_results,
        "findings": findings,
        "llm_findings": llm_findings,
        "conflict_report": conflict_report,
        "global_issues": global_issues,
        "report": report,
    }
