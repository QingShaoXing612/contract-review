"""确定性合规规则定义（Section 7.2）。

MVP 阶段用 Python dataclass 定义规则，后续迁移到 YAML 配置。
每条规则对应一个可量化的法律强制性规定，0 幻觉。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from ..core.models import Clause, ReviewFinding, RiskLevel, Stance


@dataclass
class ComplianceRule:
    """单条合规审查规则。"""

    rule_id: str
    description: str  # e.g. "租赁期限不得超过二十年"
    source: str  # e.g. "《民法典》第705条"
    contract_types: list[str]  # 适用合同类型
    check: Callable[[Clause, dict], ReviewFinding | None]  # 检查函数
    on_violation: RiskLevel = RiskLevel.HIGH
    ocr_behavior: str = "soft"  # "hard"=下硬结论, "soft"=OCR文本只提示


# ═══════════════════════════════════════════════════════════════════════════════
# 工具：从条款文本提取数值
# ═══════════════════════════════════════════════════════════════════════════════


def _extract_years(text: str) -> int | None:
    """从文本提取年数。"""
    m = re.search(r"(\d+)\s*年", text)
    return int(m.group(1)) if m else None


def _extract_months(text: str) -> int | None:
    """从文本提取月数。"""
    m = re.search(r"(\d+)\s*个?\s*月", text)
    return int(m.group(1)) if m else None


def _extract_amount(text: str) -> float | None:
    """从文本提取金额。"""
    m = re.search(r"(\d[\d,.]*)\s*万?\s*元", text)
    if not m:
        return None
    val = float(m.group(1).replace(",", "").replace("，", ""))
    if "万" in m.group(0):
        val *= 10000
    return val


def _text_has_any(text: str, keywords: list[str]) -> bool:
    """检查文本是否包含任一关键词。"""
    return any(kw in text for kw in keywords)


# ═══════════════════════════════════════════════════════════════════════════════
# 规则实现
# ═══════════════════════════════════════════════════════════════════════════════


def _check_lease_term_limit(clause: Clause, context: dict) -> ReviewFinding | None:
    """R001：租赁期限不得超过二十年（民法典第705条）。"""
    text = clause.text
    years = _extract_years(text)
    months = _extract_months(text)

    total_months = None
    if years is not None:
        total_months = years * 12
    elif months is not None:
        total_months = months

    if total_months is None:
        return None  # 无法提取期限，跳过

    limit_months = 240  # 20 年
    if total_months <= limit_months:
        return None  # 合规

    is_ocr = context.get("is_ocr", False)
    return ReviewFinding(
        clause_id=clause.clause_id,
        checkpoint="租赁期限不得超过二十年",
        stance=context.get("stance", Stance.NEUTRAL),
        risk_level=RiskLevel.FATAL,
        reason=f"租赁期限 {total_months} 个月（{total_months/12:.1f} 年），超过法定上限 20 年",
        suggestion="建议修改租赁期限至 20 年以内，或采用续租方式" if not is_ocr
        else "OCR 文本，请人工核实实际租赁期限",
        confidence=0.4 if is_ocr else 1.0,
        need_human_review=is_ocr,
    )


def _check_deposit_limit(clause: Clause, context: dict) -> ReviewFinding | None:
    """R002：定金不得超过主合同标的额 20%（民法典第586条）。"""
    text = clause.text
    if not _text_has_any(text, ["定金"]):
        return None

    deposit = _extract_amount(text)
    total_amount = context.get("total_amount")

    if deposit is None or total_amount is None:
        return None

    ratio = deposit / total_amount if total_amount > 0 else 0
    if ratio <= 0.2:
        return None

    is_ocr = context.get("is_ocr", False)
    return ReviewFinding(
        clause_id=clause.clause_id,
        checkpoint="定金不得超过主合同标的额 20%",
        stance=context.get("stance", Stance.NEUTRAL),
        risk_level=RiskLevel.FATAL,
        reason=f"定金 {deposit:,.0f} 元，占合同总额 {total_amount:,.0f} 元的 {ratio*100:.1f}%，超过法定上限 20%",
        suggestion="超过 20% 部分不产生定金效力，建议调整" if not is_ocr
        else "OCR 文本，请人工核实定金和合同总额数值",
        confidence=0.4 if is_ocr else 1.0,
        need_human_review=is_ocr,
    )


def _check_essential_clause(clause: Clause, context: dict) -> ReviewFinding | None:
    """R003：检查必备条款是否存在。"""
    # 此规则在遍历所有条款后由引擎调用，不直接检查单个条款
    return None


def _check_interest_rate(clause: Clause, context: dict) -> ReviewFinding | None:
    """R004：借款利率不得超过国家规定（民法典第680条）。"""
    text = clause.text
    if not _text_has_any(text, ["利率", "利息", "年利率"]):
        return None

    # 查找百分比利率
    m = re.search(r"(?:年利率|利率|利息).*?(\d+(?:\.\d+)?)\s*%", text)
    if not m:
        return None

    rate = float(m.group(1))
    lpr_limit = 14.8  # 模拟 LPR 4 倍上限

    if rate <= lpr_limit:
        return None

    return ReviewFinding(
        clause_id=clause.clause_id,
        checkpoint="借款利率合规性",
        stance=context.get("stance", Stance.NEUTRAL),
        risk_level=RiskLevel.FATAL,
        reason=f"约定年利率 {rate}%，超过 LPR 4 倍参考上限（约 {lpr_limit}%）",
        suggestion="建议调整利率至法定上限以内",
        confidence=0.8,
        need_human_review=True,
    )


def _check_labor_probation(clause: Clause, context: dict) -> ReviewFinding | None:
    """R005：试用期不得超过法定上限（劳动合同法第19条）。"""
    text = clause.text
    if not _text_has_any(text, ["试用期"]):
        return None

    m = re.search(r"试用期.*?(\d+)\s*个?\s*月", text)
    if not m:
        return None

    probation = int(m.group(1))
    contract_years = _extract_years(text) or 3  # 默认 3 年

    if contract_years < 1:
        limit = 1
    elif contract_years < 3:
        limit = 2
    else:
        limit = 6

    if probation <= limit:
        return None

    return ReviewFinding(
        clause_id=clause.clause_id,
        checkpoint="试用期不得超过法定上限",
        stance=context.get("stance", Stance.NEUTRAL),
        risk_level=RiskLevel.HIGH,
        reason=f"约定试用期 {probation} 个月，合同期限 {contract_years} 年，法定上限 {limit} 个月",
        suggestion=f"建议修改试用期为 {limit} 个月以内",
        confidence=1.0,
        need_human_review=False,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 规则注册表
# ═══════════════════════════════════════════════════════════════════════════════

RULES: list[ComplianceRule] = [
    ComplianceRule(
        rule_id="R001", description="租赁期限不得超过二十年",
        source="《民法典》第705条",
        contract_types=["房屋租赁合同"],
        check=_check_lease_term_limit,
        on_violation=RiskLevel.FATAL,
    ),
    ComplianceRule(
        rule_id="R002", description="定金不得超过主合同标的额 20%",
        source="《民法典》第586条",
        contract_types=["房屋租赁合同", "买卖合同", "服务合同"],
        check=_check_deposit_limit,
        on_violation=RiskLevel.FATAL,
    ),
    ComplianceRule(
        rule_id="R004", description="借款利率合规性",
        source="《民法典》第680条",
        contract_types=["借款合同"],
        check=_check_interest_rate,
        on_violation=RiskLevel.FATAL,
    ),
    ComplianceRule(
        rule_id="R005", description="试用期不得超过法定上限",
        source="《劳动合同法》第19条",
        contract_types=["劳动合同"],
        check=_check_labor_probation,
        on_violation=RiskLevel.HIGH,
    ),
]
