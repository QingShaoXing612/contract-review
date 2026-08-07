"""双轨冲突检测（Section 7.5）。

对比确定性规则引擎（rule engine）与 LLM 审查结论：
- 一致 (agreement)：两者发现同一问题
- 互补 (complement)：一方发现另一方未覆盖的问题
- 矛盾 (contradiction)：两者对同一问题给出相反结论 → rule_llm_conflict=True
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from ..core.models import ReviewFinding

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# 数据类型
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class ConflictReport:
    """双轨冲突检测报告。"""

    rule_findings_count: int = 0
    llm_findings_count: int = 0

    # 分类统计
    agreements: int = 0  # 两者都发现的问题
    llm_only: int = 0  # 仅 LLM 发现
    rule_only: int = 0  # 仅规则引擎发现
    contradictions: int = 0  # 两者结论矛盾

    # 合并后的全量 finding（去除重复）
    merged_findings: list[ReviewFinding] = field(default_factory=list)

    # 是否有规则与 LLM 的根本矛盾（触发强制人工复核）
    has_conflict: bool = False
    conflict_details: list[str] = field(default_factory=list)


# ═══════════════════════════════════════════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════════════════════════════════════════


def detect_conflicts(
    rule_findings: list[ReviewFinding],
    llm_findings: list[ReviewFinding],
) -> ConflictReport:
    """对比规则引擎和 LLM 的审查结论。

    Args:
        rule_findings: 确定性规则引擎产出
        llm_findings: LLM 审查产出（可能已经过防幻觉校验）

    Returns:
        ConflictReport 包含分类统计、合并结果和冲突标记
    """
    report = ConflictReport(
        rule_findings_count=len(rule_findings),
        llm_findings_count=len(llm_findings),
    )

    # 空列表快速路径
    if not rule_findings and not llm_findings:
        return report

    if not rule_findings:
        report.llm_only = len(llm_findings)
        report.merged_findings = list(llm_findings)
        return report

    if not llm_findings:
        report.rule_only = len(rule_findings)
        report.merged_findings = list(rule_findings)
        return report

    # ── 对齐 (alignment)：按 clause_id + checkpoint 语义匹配 ──
    matched_llm: set[int] = set()
    matched_rule: set[int] = set()

    for ri, rf in enumerate(rule_findings):
        for li, lf in enumerate(llm_findings):
            if li in matched_llm:
                continue

            relation = _classify_relation(rf, lf)
            if relation == "agreement":
                report.agreements += 1
                matched_rule.add(ri)
                matched_llm.add(li)
                # 统一：保留置信度更高的那个
                if rf.confidence >= lf.confidence:
                    report.merged_findings.append(rf)
                else:
                    report.merged_findings.append(lf)
                break
            elif relation == "contradiction":
                report.contradictions += 1
                matched_rule.add(ri)
                matched_llm.add(li)
                # 两个都保留，标记冲突
                rf.reason += " [⚡ 与LLM结论矛盾]"
                lf.reason += " [⚡ 与规则引擎结论矛盾]"
                report.merged_findings.append(rf)
                report.merged_findings.append(lf)
                report.has_conflict = True
                report.conflict_details.append(
                    f"规则 [{rf.checkpoint}] vs LLM [{lf.checkpoint}]: "
                    f"规则={rf.risk_level.value} LLM={lf.risk_level.value}"
                )
                break

    # ── 未匹配的规则 finding（rule_only）──
    for ri, rf in enumerate(rule_findings):
        if ri not in matched_rule:
            report.rule_only += 1
            report.merged_findings.append(rf)

    # ── 未匹配的 LLM finding（llm_only）──
    for li, lf in enumerate(llm_findings):
        if li not in matched_llm:
            report.llm_only += 1
            report.merged_findings.append(lf)

    logger.info(
        "双轨冲突检测完成: 一致=%d 规则独有=%d LLM独有=%d 矛盾=%d",
        report.agreements, report.rule_only, report.llm_only, report.contradictions,
    )

    if report.has_conflict:
        logger.warning("双轨冲突: %s", "; ".join(report.conflict_details[:3]))

    return report


# ═══════════════════════════════════════════════════════════════════════════════
# 关系分类
# ═══════════════════════════════════════════════════════════════════════════════


def _classify_relation(rf: ReviewFinding, lf: ReviewFinding) -> str:
    """判断一条规则 finding 和一条 LLM finding 的关系。

    Returns:
        "agreement" | "contradiction" | "unrelated"
    """
    # 同一 clause 内
    same_clause = (
        rf.clause_id == lf.clause_id
        or (not rf.clause_id and not lf.clause_id)
    )

    # 同一 checkpoint（关键词重叠度）
    checkpoint_overlap = _keyword_overlap(rf.checkpoint, lf.checkpoint)

    # 同一风险主题（reason 关键词重叠）
    reason_overlap = _keyword_overlap(rf.reason, lf.reason)

    # 判断
    if same_clause and checkpoint_overlap >= 0.2:
        # 同一 clause + 主题相关 → 对比风险等级
        if _same_risk_direction(rf, lf):
            return "agreement"
        else:
            return "contradiction"

    if reason_overlap >= 0.3 or checkpoint_overlap >= 0.5:
        if _same_risk_direction(rf, lf):
            return "agreement"
        else:
            return "contradiction"

    return "unrelated"


def _keyword_overlap(a: str, b: str) -> float:
    """两个短文本的关键词重叠度（基于双字 bigram Jaccard）。"""
    def _bigrams(s: str) -> set[str]:
        import re
        chars = re.findall(r"[一-鿿]", s)
        return {chars[i] + chars[i + 1] for i in range(len(chars) - 1)}

    bg_a = _bigrams(a)
    bg_b = _bigrams(b)

    if not bg_a or not bg_b:
        return 0.0

    return len(bg_a & bg_b) / max(len(bg_a), len(bg_b))


def _same_risk_direction(rf: ReviewFinding, lf: ReviewFinding) -> bool:
    """判断两者风险方向是否一致。

    一致 = 两者都认为有问题（不同严重程度仍算一致）
    矛盾 = 一方认为高风险/致命，另一方认为无风险/提示
    """
    rule_severe = rf.risk_level.value in ("致命", "高风险")
    llm_severe = lf.risk_level.value in ("致命", "高风险")

    # 如果两者严重程度相同 → 一致
    if rule_severe == llm_severe:
        return True

    # 一方"致命"另一方"提示" → 算矛盾
    if rf.risk_level.value == "致命" and lf.risk_level.value == "提示":
        return False
    if lf.risk_level.value == "致命" and rf.risk_level.value == "提示":
        return False

    return True
