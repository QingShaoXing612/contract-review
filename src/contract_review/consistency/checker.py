"""跨条款全局一致性分析（Section 8）。

检测条款间的数值冲突、逻辑矛盾、主体不一致。
"""

from __future__ import annotations

import logging
import re

from ..core.models import Clause, ContractMeta, GlobalIssue, RiskLevel

logger = logging.getLogger(__name__)


def analyze_consistency(
    clauses: list[Clause],
    *,
    contract_meta: ContractMeta | None = None,
) -> list[GlobalIssue]:
    """跨条款全局一致性分析。

    检测：数值冲突、逻辑矛盾、必备条款缺失。
    """
    if len(clauses) < 2:
        return []

    issues: list[GlobalIssue] = []

    issues.extend(_check_amount_conflicts(clauses))
    issues.extend(_check_date_logic(clauses))
    issues.extend(_check_party_consistency(clauses, contract_meta))

    # 排序：致命在前
    severity = {"致命": 0, "高风险": 1, "提示": 2}
    issues.sort(key=lambda i: severity.get(i.risk_level.value if hasattr(i.risk_level, 'value') else str(i.risk_level), 99))

    logger.info("一致性分析完成: %d 个全局问题", len(issues))
    return issues


def _extract_all_amounts(text: str) -> list[tuple[float, str]]:
    """提取文本中所有金额及上下文标签。"""
    results: list[tuple[float, str]] = []
    # 匹配 "标签：X元" 或 "X元" + 前后文
    for m in re.finditer(
        r"(?:([月年总押]租?[金价额款]?)[：:＝=]?\s*)?(\d[\d,.]*)\s*(万)?\s*元",
        text,
    ):
        label = m.group(1) or ""
        val = float(m.group(2).replace(",", ""))
        if m.group(3):
            val *= 10000
        # 取前后 10 字符作为上下文
        ctx_start = max(0, m.start() - 10)
        ctx_end = min(len(text), m.end() + 10)
        ctx = text[ctx_start:ctx_end]
        results.append((val, ctx.strip()))
    return results


def _check_amount_conflicts(clauses: list[Clause]) -> list[GlobalIssue]:
    """检测金额冲突：不同条款中同一概念出现不同数值。"""
    issues: list[GlobalIssue] = []
    amounts_by_label: dict[str, list[tuple[float, str, str]]] = {}

    for c in clauses:
        for val, ctx in _extract_all_amounts(c.text):
            # 按标签分组
            label = ""
            for kw in ["月租金", "月租", "押金", "总价", "违约金", "定金"]:
                if kw in ctx:
                    label = kw
                    break
            if label:
                if label not in amounts_by_label:
                    amounts_by_label[label] = []
                amounts_by_label[label].append((val, c.clause_id, ctx))

    for label, entries in amounts_by_label.items():
        if len(entries) < 2:
            continue
        values = [e[0] for e in entries]
        if max(values) - min(values) > 0.01:
            clause_ids = list({e[1] for e in entries})
            issues.append(GlobalIssue(
                issue_type="amount_conflict",
                description=f"「{label}」在不同条款中数值不一致: {[f'{v:,.0f}元' for v in values]}",
                related_clause_ids=clause_ids,
                risk_level=RiskLevel.FATAL,
                suggestion=f"请核实{label}的正确金额并在所有相关条款中统一",
            ))

    return issues


def _check_date_logic(clauses: list[Clause]) -> list[GlobalIssue]:
    """检测日期逻辑：开始日期是否晚于结束日期等。"""
    issues: list[GlobalIssue] = []
    dates: list[tuple[tuple[int, int, int], str, str]] = []

    for c in clauses:
        for m in re.finditer(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", c.text):
            d = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            dates.append((d, c.clause_id, c.text[:60]))

    for i in range(len(dates)):
        for j in range(i + 1, len(dates)):
            d1, cid1, ctx1 = dates[i]
            d2, cid2, ctx2 = dates[j]
            label1 = "开始" if any(kw in ctx1 for kw in ["起", "自", "开始", "起始"]) else "日期"
            label2 = "结束" if any(kw in ctx2 for kw in ["至", "止", "截止", "届满"]) else "日期"

            if label1 == "开始" and label2 == "结束" and d1 >= d2:
                issues.append(GlobalIssue(
                    issue_type="date_logic",
                    description=f"{label1}日期 {d1} 晚于或等于{label2}日期 {d2}",
                    related_clause_ids=[cid1, cid2],
                    risk_level=RiskLevel.FATAL,
                    suggestion="请核实合同起止日期是否正确",
                ))

    return issues


def _check_party_consistency(
    clauses: list[Clause],
    contract_meta: ContractMeta | None,
) -> list[GlobalIssue]:
    """检测主体一致性：合同首部与签署部分的当事人名称是否一致。"""
    issues: list[GlobalIssue] = []
    if not contract_meta or not contract_meta.parties:
        return issues

    parties = contract_meta.parties
    # 检查尾部签署区是否包含相同当事人
    # 取最后一个条款作为签署区参考
    non_preamble = [c for c in clauses if c.clause_id != "PREAMBLE"]
    if len(non_preamble) < 2:
        return issues
    # 尾条款 = 最后 1 条（通常为签署区）
    tail_text = non_preamble[-1].text

    for party in parties:
        if party not in tail_text:
            # 检查是否可能是简称差异
            short_name = party[:2] if len(party) > 2 else party
            if short_name in tail_text:
                continue  # 简称匹配，OK
            issues.append(GlobalIssue(
                issue_type="party_mismatch",
                description=f"当事人「{party}」未出现在合同尾部签署区",
                related_clause_ids=[non_preamble[-1].clause_id],
                risk_level=RiskLevel.HIGH,
                suggestion="请确认签署信息是否完整，或补充该当事人的签署栏",
            ))

    return issues
