"""LangGraph 管线编排（Section 12）。

将线性 S1→S9 管线迁移为有状态图：
- 分支 (branch)：分类置信度低 → LLM 重分类
- 重试 (retry)：LLM 断路器熔断 → 降级继续
- 中断 (halt)：BLOCKING 错误 → 提前退出
- 可回溯 (traceable)：每步的状态变更记录在 PipelineState 中
"""

from __future__ import annotations

import logging
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from ..core.models import Stance

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# 状态定义
# ═══════════════════════════════════════════════════════════════════════════════


class PipelineState(TypedDict, total=False):
    """全管线共享状态——在每个节点间传递。"""

    # ── 输入 ──
    file_path: str
    stance: str
    use_llm: bool

    # ── S1 输出 ──
    import_result: Any  # ImportResult
    import_error: str

    # ── S2 输出 ──
    contract_meta: Any  # ContractMeta
    classification_error: str

    # ── S3 输出 ──
    desensitize_map: Any  # DesensitizeMap

    # ── S4 输出 ──
    clauses: list[Any]  # list[Clause]

    # ── S5 输出 ──
    cross_validations: list[Any]
    extraction_results: list[Any]

    # ── S6 输出 ──
    retrieval_hit_count: int

    # ── S7 输出 ──
    findings: list[Any]  # list[ReviewFinding]
    llm_findings: list[Any]
    conflict_report: Any  # ConflictReport | None
    hallucination_detected: bool
    rule_llm_conflict: bool

    # ── S8 输出 ──
    global_issues: list[Any]  # list[GlobalIssue]

    # ── S9 输出 ──
    report: Any  # ContractReviewReport

    # ── 控制标志 ──
    halted: bool
    halt_reason: str
    degradation_notes: list[str]
    stage_errors: list[str]


# ═══════════════════════════════════════════════════════════════════════════════
# 节点函数
# ═══════════════════════════════════════════════════════════════════════════════


def _node_import(state: PipelineState) -> PipelineState:
    """S1: 文件导入。BLOCKING 错误 → 中断管线。"""
    state.setdefault("degradation_notes", [])
    state.setdefault("stage_errors", [])

    try:
        from ..importing import parse_contract
        from ..importing.exceptions import EncryptedPDFError, OCRFailureError, UnsupportedFormatError

        ir = parse_contract(state["file_path"], stance=state.get("stance", "中立"))
        state["import_result"] = ir
        state["import_error"] = ""
        logger.info("[LangGraph S1] 导入完成: %s", state["file_path"])
    except (EncryptedPDFError, OCRFailureError, UnsupportedFormatError) as exc:
        state["import_error"] = str(exc)
        state["halted"] = True
        state["halt_reason"] = f"S1 BLOCKING: {exc}"
        logger.error("[LangGraph S1] BLOCKING 错误，中断: %s", exc)
        return state
    except Exception as exc:
        state["import_error"] = str(exc)
        state["stage_errors"].append(f"S1: {exc}")
        logger.warning("[LangGraph S1] 非致命错误: %s", exc)

    return state


def _node_classify(state: PipelineState) -> PipelineState:
    """S2: 合同分类。

    低置信度 + use_llm=True → 自动走 LLM 重分类。
    """
    if state.get("halted"):
        return state

    try:
        from ..classification import classify_contract

        ir = state["import_result"]
        cm = classify_contract(ir, use_llm=state.get("use_llm", False))
        state["contract_meta"] = cm

        if cm.type_confidence < 0.5:
            state["degradation_notes"].append(
                f"合同分类置信度低 ({cm.type_confidence:.0%})，可能影响后续规则匹配"
            )
            logger.warning(
                "[LangGraph S2] 分类置信度低: type=%s confidence=%.2f",
                cm.contract_type, cm.type_confidence,
            )

        logger.info("[LangGraph S2] 分类: %s (%.0f%%)", cm.contract_type, cm.type_confidence * 100)
    except Exception as exc:
        state["classification_error"] = str(exc)
        state["stage_errors"].append(f"S2: {exc}")
        logger.warning("[LangGraph S2] 分类失败: %s", exc)

    return state


def _node_desensitize(state: PipelineState) -> PipelineState:
    """S3: 信息脱敏。"""
    if state.get("halted"):
        return state

    try:
        from ..desensitization import desensitize

        dm = desensitize(
            state["import_result"],
            contract_meta=state.get("contract_meta"),
        )
        state["desensitize_map"] = dm
        logger.info("[LangGraph S3] 脱敏: %d 个 span", len(dm.spans))
    except Exception as exc:
        state["stage_errors"].append(f"S3: {exc}")
        logger.warning("[LangGraph S3] 脱敏失败: %s", exc)

    return state


def _node_chunk(state: PipelineState) -> PipelineState:
    """S4: 合同切块。"""
    if state.get("halted"):
        return state

    try:
        from ..chunking import chunk_contract

        clauses = chunk_contract(
            state["import_result"],
            contract_meta=state.get("contract_meta"),
        )
        state["clauses"] = clauses
        logger.info("[LangGraph S4] 切块: %d 条", len(clauses))
    except Exception as exc:
        state["stage_errors"].append(f"S4: {exc}")
        state["clauses"] = []
        logger.warning("[LangGraph S4] 切块失败: %s", exc)

    return state


def _node_parse(state: PipelineState) -> PipelineState:
    """S5: 条款解析 + 交叉验证。"""
    if state.get("halted"):
        return state

    try:
        from ..parsing import parse_clauses, validate_clauses

        xv = validate_clauses(
            state["clauses"],
            contract_meta=state.get("contract_meta"),
        )
        ext = parse_clauses(
            state["clauses"],
            contract_meta=state.get("contract_meta"),
            use_llm=state.get("use_llm", False),
        )
        state["cross_validations"] = xv
        state["extraction_results"] = ext
        logger.info("[LangGraph S5] 验证=%d 抽取=%d", len(xv), len(ext))
    except Exception as exc:
        state["stage_errors"].append(f"S5: {exc}")
        state["cross_validations"] = []
        state["extraction_results"] = []
        logger.warning("[LangGraph S5] 解析失败: %s", exc)

    return state


def _node_retrieve(state: PipelineState) -> PipelineState:
    """S6: 知识库检索。"""
    if state.get("halted"):
        return state

    retrieval_hits = 0
    try:
        from ..retrieval import retrieve

        for clause in state.get("clauses", []):
            if clause.clause_id == "PREAMBLE":
                continue
            result = retrieve(
                clause,
                contract_type=state.get("contract_meta", {}).contract_type
                if hasattr(state.get("contract_meta", {}), "contract_type")
                else "",
            )
            retrieval_hits += result.total_hits

        state["retrieval_hit_count"] = retrieval_hits
        logger.info("[LangGraph S6] 检索: %d hits", retrieval_hits)

        if retrieval_hits == 0 and state.get("clauses"):
            state["degradation_notes"].append(
                "知识库检索零命中，合规检查缺乏法条支撑"
            )
            logger.warning("[LangGraph S6] 零命中")

    except Exception as exc:
        state["stage_errors"].append(f"S6: {exc}")
        logger.warning("[LangGraph S6] 检索失败: %s", exc)

    return state


def _node_compliance(state: PipelineState) -> PipelineState:
    """S7: 合规审查（规则引擎 + LLM 双轨）。"""
    if state.get("halted"):
        return state

    try:
        from ..compliance import (
            check_essential_clauses,
            run_rules,
        )

        cm = state.get("contract_meta")
        clauses = state.get("clauses", [])
        stance_raw = state.get("stance", "中立")
        stance = Stance(stance_raw) if isinstance(stance_raw, str) else stance_raw

        findings = run_rules(clauses, contract_meta=cm, stance=stance)
        findings += check_essential_clauses(clauses, cm)

        llm_findings: list = []
        conflict_report = None
        hallucination_flag = False
        rule_llm_conflict_flag = False

        if state.get("use_llm", False) and findings:
            try:
                from ..compliance import (
                    check_hallucination,
                    detect_conflicts,
                    run_llm_review,
                )

                llm_findings = run_llm_review(clauses, contract_meta=cm, stance=stance)
                if llm_findings:
                    llm_findings = check_hallucination(llm_findings)
                    conflict_report = detect_conflicts(findings, llm_findings)
                    findings = conflict_report.merged_findings
                    hallucination_flag = _has_hallucination_flag(llm_findings)
                    rule_llm_conflict_flag = conflict_report.has_conflict

                    logger.info(
                        "[LangGraph S7] LLM 双轨: rule=%d llm=%d conflict=%s",
                        conflict_report.rule_findings_count,
                        conflict_report.llm_findings_count,
                        conflict_report.has_conflict,
                    )
            except Exception as exc:
                state["degradation_notes"].append(f"LLM 审查降级: {exc}")
                logger.warning("[LangGraph S7] LLM 降级: %s", exc)

        state["findings"] = findings
        state["llm_findings"] = llm_findings
        state["conflict_report"] = conflict_report
        state["hallucination_detected"] = hallucination_flag
        state["rule_llm_conflict"] = rule_llm_conflict_flag
        logger.info("[LangGraph S7] 合规: %d 发现", len(findings))

    except Exception as exc:
        state["stage_errors"].append(f"S7: {exc}")
        state["findings"] = []
        logger.warning("[LangGraph S7] 合规检查失败: %s", exc)

    return state


def _node_consistency(state: PipelineState) -> PipelineState:
    """S8: 全局一致性。"""
    if state.get("halted"):
        return state

    try:
        from ..consistency import analyze_consistency

        issues = analyze_consistency(
            state.get("clauses", []),
            contract_meta=state.get("contract_meta"),
        )
        state["global_issues"] = issues
        logger.info("[LangGraph S8] 一致性: %d 项", len(issues))
    except Exception as exc:
        state["stage_errors"].append(f"S8: {exc}")
        state["global_issues"] = []
        logger.warning("[LangGraph S8] 一致性失败: %s", exc)

    return state


def _node_report(state: PipelineState) -> PipelineState:
    """S9: 报告生成。"""
    if state.get("halted"):
        return state

    try:
        from ..reporting import generate_report

        cm = state.get("contract_meta")
        ir = state.get("import_result")
        report = generate_report(
            cm,
            ir.meta if hasattr(ir, "meta") else _empty_doc_meta(),
            state.get("findings", []),
            state.get("global_issues", []),
            hallucination_detected=state.get("hallucination_detected", False),
            rule_llm_conflict=state.get("rule_llm_conflict", False),
        )
        state["report"] = report
        logger.info("[LangGraph S9] 报告: score=%.0f", report.score)
    except Exception as exc:
        state["stage_errors"].append(f"S9: {exc}")
        logger.warning("[LangGraph S9] 报告生成失败: %s", exc)

    return state


def _node_finalize(state: PipelineState) -> PipelineState:
    """汇总：将降级记录和错误写入报告。"""
    notes = state.get("degradation_notes", [])
    errors = state.get("stage_errors", [])

    if notes and "report" in state:
        report = state["report"]
        if hasattr(report, "summary") and report.summary:
            suffix = "；" + "；".join(notes[:3])
            if len(report.summary) + len(suffix) < 500:
                report.summary += suffix

    if errors:
        logger.warning("[LangGraph] %d 阶段错误: %s", len(errors), errors[:3])

    logger.info(
        "[LangGraph] 管线完成: halted=%s notes=%d errors=%d",
        state.get("halted", False), len(notes), len(errors),
    )
    return state


# ═══════════════════════════════════════════════════════════════════════════════
# 条件路由
# ═══════════════════════════════════════════════════════════════════════════════


def _should_halt(state: PipelineState) -> str:
    """BLOCKING 错误 → END；否则继续。"""
    return "finalize" if state.get("halted") else "continue"


# ═══════════════════════════════════════════════════════════════════════════════
# 图构建
# ═══════════════════════════════════════════════════════════════════════════════


def build_graph() -> StateGraph:
    """构建全流程管线 StateGraph。

    Returns:
        编译后的 StateGraph（可 .invoke() 执行）
    """
    graph = StateGraph(PipelineState)

    # ── 注册节点 ──
    graph.add_node("import", _node_import)
    graph.add_node("classify", _node_classify)
    graph.add_node("desensitize", _node_desensitize)
    graph.add_node("chunk", _node_chunk)
    graph.add_node("parse", _node_parse)
    graph.add_node("retrieve", _node_retrieve)
    graph.add_node("compliance", _node_compliance)
    graph.add_node("consistency", _node_consistency)
    graph.add_node("report", _node_report)
    graph.add_node("finalize", _node_finalize)

    # ── 设置入口 ──
    graph.set_entry_point("import")

    # ── 边：线性主流 + BLOCKING 时短路 ──
    # 每个阶段后检查是否需要中断
    graph.add_conditional_edges(
        "import",
        _should_halt,
        {"continue": "classify", "finalize": "finalize"},
    )
    graph.add_conditional_edges(
        "classify",
        _should_halt,
        {"continue": "desensitize", "finalize": "finalize"},
    )
    # S3~S8 线性连接（非阻断性阶段错误不中断）
    graph.add_edge("desensitize", "chunk")
    graph.add_edge("chunk", "parse")
    graph.add_edge("parse", "retrieve")
    graph.add_edge("retrieve", "compliance")
    graph.add_edge("compliance", "consistency")
    graph.add_edge("consistency", "report")
    graph.add_edge("report", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()


# ═══════════════════════════════════════════════════════════════════════════════
# 对外 API（兼容现有 run_pipeline 签名）
# ═══════════════════════════════════════════════════════════════════════════════


def run_pipeline_graph(
    file_path: str,
    *,
    stance: Stance | str = Stance.NEUTRAL,
    use_llm: bool = False,
) -> dict[str, Any]:
    """使用 LangGraph 运行全流程管线。

    签名与 orchestration.pipeline.run_pipeline() 完全兼容，
    只是底层从线性调用改为状态图执行。

    Args:
        file_path: 合同文件路径
        stance: 审查立场
        use_llm: 是否启用 LLM 审查

    Returns:
        dict 包含所有阶段输出
    """
    graph = build_graph()

    initial_state: PipelineState = {
        "file_path": str(file_path),
        "stance": stance.value if isinstance(stance, Stance) else stance,
        "use_llm": use_llm,
        "halted": False,
        "halt_reason": "",
        "degradation_notes": [],
        "stage_errors": [],
    }

    final_state = graph.invoke(initial_state)

    return _state_to_result(final_state)


# ═══════════════════════════════════════════════════════════════════════════════
# 辅助
# ═══════════════════════════════════════════════════════════════════════════════


def _state_to_result(state: PipelineState) -> dict[str, Any]:
    """将 PipelineState 转换为与原有 run_pipeline() 相同的 dict 格式。"""
    return {
        "import_result": state.get("import_result"),
        "contract_meta": state.get("contract_meta"),
        "desensitize_map": state.get("desensitize_map"),
        "clauses": state.get("clauses", []),
        "cross_validations": state.get("cross_validations", []),
        "extraction_results": state.get("extraction_results", []),
        "findings": state.get("findings", []),
        "llm_findings": state.get("llm_findings", []),
        "conflict_report": state.get("conflict_report"),
        "global_issues": state.get("global_issues", []),
        "report": state.get("report"),
        # ── LangGraph 特有 ──
        "halted": state.get("halted", False),
        "halt_reason": state.get("halt_reason", ""),
        "degradation_notes": state.get("degradation_notes", []),
        "stage_errors": state.get("stage_errors", []),
    }


def _has_hallucination_flag(llm_findings: list) -> bool:
    """检查 LLM findings 中是否存在未验证的法条引用。"""
    for f in llm_findings:
        if f.confidence < 0.5 and f.law_refs:
            return True
    return False


def _empty_doc_meta():
    """空文档元信息（降级用）。"""
    from ..core.models import DocumentMeta
    return DocumentMeta()
