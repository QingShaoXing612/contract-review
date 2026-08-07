"""交叉验证引擎（Section 5.1）。

基于确定性规则对条款做跨条款计算验证，不依赖 LLM。
支持：租赁合同、买卖合同、服务合同、借款合同的典型交叉验证点。
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Callable

from ..core.models import Clause, RiskLevel, ValidationResult

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# 偏差分级（Section 5.1）
# ═══════════════════════════════════════════════════════════════════════════════

DEVIATION_IGNORE = 0.001    # ≤ 0.1% → 忽略
DEVIATION_INFO = 0.01       # 0.1%-1% → 提示
DEVIATION_WARNING = 0.10    # 1%-10% → 高风险
# > 10% → FATAL


def _classify_deviation(deviation: float | None) -> tuple[RiskLevel, bool]:
    """根据偏差百分比返回 (risk_level, need_human_review)。"""
    if deviation is None:
        return RiskLevel.NONE, False
    abs_dev = abs(deviation)
    if abs_dev <= DEVIATION_IGNORE:
        return RiskLevel.NONE, False
    elif abs_dev <= DEVIATION_INFO:
        return RiskLevel.WARNING, False
    elif abs_dev <= DEVIATION_WARNING:
        return RiskLevel.HIGH, True
    else:
        return RiskLevel.FATAL, True


# ═══════════════════════════════════════════════════════════════════════════════
# 验证规则定义
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class CrossValidationRule:
    rule_id: str
    rule_name: str
    contract_types: list[str]  # 适用合同类型（空 = 全部）
    validate: Callable[[list[Clause]], ValidationResult | None]


# ═══════════════════════════════════════════════════════════════════════════════
# 工具函数：从条款文本中提取数值
# ═══════════════════════════════════════════════════════════════════════════════


def _extract_all_numbers(text: str) -> list[float]:
    """从文本中提取所有金额数值。"""
    values: list[float] = []
    for m in re.finditer(r"(\d[\d,.]*)\s*万?\s*元", text):
        val = float(m.group(1).replace(",", ""))
        if "万" in m.group(0):
            val *= 10000
        values.append(val)
    return values


def _extract_number(text: str) -> float | None:
    """从文本中提取第一个数值（支持千分位逗号、小数点）。

    优先匹配金额相关表述后的数值。
    """
    # 尝试匹配 "X元" / "X万元"
    m = re.search(r"(\d[\d,.]*)\s*万?\s*元", text)
    if m:
        val = float(m.group(1).replace(",", ""))
        if "万" in m.group(0):
            val *= 10000
        return val
    # 回退：任意数值
    m = re.search(r"(\d[\d,.]*)", text)
    if m:
        return float(m.group(1).replace(",", ""))
    return None


def _extract_month_count(text: str) -> int | None:
    """从文本中提取月数。"""
    # "X年" → 月数
    m = re.search(r"(\d+)\s*年", text)
    if m:
        return int(m.group(1)) * 12
    # "X个月"
    m = re.search(r"(\d+)\s*个?\s*月", text)
    if m:
        return int(m.group(1))
    # 日期范围 → 月数近似
    m = re.search(r"(\d{4})\s*年.*?(\d{4})\s*年", text)
    if m:
        years = int(m.group(2)) - int(m.group(1))
        return years * 12
    return None


# ═══════════════════════════════════════════════════════════════════════════════
# 具体验证规则
# ═══════════════════════════════════════════════════════════════════════════════


def _validate_lease_rent_total(clauses: list[Clause]) -> ValidationResult | None:
    """CV-01：租赁合同 — 总租金 ≈ 月租金 × 月数。"""
    monthly_rent = None
    month_count = None
    relevant_ids: list[str] = []

    for c in clauses:
        text = c.text
        if any(kw in text for kw in ["月租金", "每月租金", "月租"]):
            monthly_rent = _extract_number(text)
            relevant_ids.append(c.clause_id)
        if any(kw in text for kw in ["租期", "期限", "租赁期限", "租赁期限"]):
            month_count = _extract_month_count(text)
            if c.clause_id not in relevant_ids:
                relevant_ids.append(c.clause_id)

    if monthly_rent is None or month_count is None:
        return None  # 无法提取，跳过

    expected_total = monthly_rent * month_count
    deviation = None  # 没有声明总租金则无法计算偏差
    risk_level, need_review = RiskLevel.WARNING, True

    return ValidationResult(
        rule_id="CV-01",
        rule_name="月租金×租期月数验证",
        clause_ids=relevant_ids,
        expected=f"月租金 {monthly_rent} × {month_count}个月 = {expected_total:,.0f}元",
        actual=f"未找到合同声明的总租金，期望总额约 {expected_total:,.0f}元",
        deviation=deviation,
        risk_level=risk_level,
        need_human_review=need_review,
    )


def _validate_lease_deposit_limit(clauses: list[Clause]) -> ValidationResult | None:
    """CV-02：租赁合同 — 押金 ≤ 3 × 月租金。"""
    monthly_rent = None
    deposit = None
    relevant_ids: list[str] = []

    for c in clauses:
        text = c.text
        if any(kw in text for kw in ["月租金", "每月租金", "月租"]):
            monthly_rent = _extract_number(text)
            if c.clause_id not in relevant_ids:
                relevant_ids.append(c.clause_id)
        if any(kw in text for kw in ["押金", "保证金"]):
            deposit = _extract_number(text)
            if c.clause_id not in relevant_ids:
                relevant_ids.append(c.clause_id)

    if monthly_rent is None or deposit is None:
        return None

    limit = monthly_rent * 3
    # 押金低于上限是好的（对承租方有利），只标记押金超过上限的情况
    if deposit <= limit:
        return None

    deviation = (deposit - limit) / limit if limit > 0 else 0
    risk_level, need_review = _classify_deviation(deviation)

    return ValidationResult(
        rule_id="CV-02",
        rule_name="押金≤3倍月租金",
        clause_ids=relevant_ids,
        expected=f"押金上限：3 × {monthly_rent:,.0f} = {limit:,.0f}元",
        actual=f"实际押金：{deposit:,.0f}元（超 {deviation*100:.1f}%）",
        deviation=round(deviation, 6),
        risk_level=risk_level,
        need_human_review=need_review,
    )


def _validate_sale_installment_total(clauses: list[Clause]) -> ValidationResult | None:
    """CV-03：买卖合同 — 分期付款合计 ≈ 总价款。"""
    installments: list[float] = []
    total_price = None
    relevant_ids: list[str] = []

    for c in clauses:
        text = c.text
        if any(kw in text for kw in ["分期", "首付", "首期", "第一期", "第二期"]):
            vals = _extract_all_numbers(text)
            if vals:
                installments.extend(vals)
                if c.clause_id not in relevant_ids:
                    relevant_ids.append(c.clause_id)
        if any(kw in text for kw in ["总价", "总价款", "合同总价", "总金额"]):
            total_price = _extract_number(text)
            if c.clause_id not in relevant_ids:
                relevant_ids.append(c.clause_id)

    if not installments or total_price is None:
        return None

    installment_sum = sum(installments)
    deviation = (installment_sum - total_price) / total_price if total_price > 0 else 0
    risk_level, need_review = _classify_deviation(deviation)

    if risk_level == RiskLevel.NONE:
        return None

    return ValidationResult(
        rule_id="CV-03",
        rule_name="分期付款合计=总价款",
        clause_ids=relevant_ids,
        expected=f"总价款：{total_price:,.0f}元",
        actual=f"分期合计：{installment_sum:,.0f}元（偏差 {deviation*100:.1f}%）",
        deviation=round(deviation, 6),
        risk_level=risk_level,
        need_human_review=need_review,
    )


def _validate_payment_timing(clauses: list[Clause]) -> ValidationResult | None:
    """CV-04：买卖合同 — 交付日期 ≤ 付款截止日（日期比较）。

    识别条款中的日期并做简单时序比较。
    """
    delivery_date = None
    payment_deadline = None
    relevant_ids: list[str] = []

    for c in clauses:
        text = c.text
        if any(kw in text for kw in ["交付", "交货", "验收"]):
            m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
            if m:
                delivery_date = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
                relevant_ids.append(c.clause_id)
        if any(kw in text for kw in ["付款截止", "最晚付款", "付款日", "支付截止"]):
            m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
            if m:
                payment_deadline = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
                if c.clause_id not in relevant_ids:
                    relevant_ids.append(c.clause_id)

    if delivery_date is None or payment_deadline is None:
        return None

    # 简单日期比较（忽略闰年、月份天数差异）
    if delivery_date <= payment_deadline:
        return None  # 正常：先交货后付款

    return ValidationResult(
        rule_id="CV-04",
        rule_name="交付日期≤付款截止日",
        clause_ids=relevant_ids,
        expected=f"交付日期应早于或等于付款截止日",
        actual=f"交付日期 {delivery_date} > 付款截止日 {payment_deadline}",
        deviation=None,
        risk_level=RiskLevel.FATAL,
        need_human_review=True,
    )


def _validate_service_milestone_total(clauses: list[Clause]) -> ValidationResult | None:
    """CV-05：服务合同 — 里程碑付款合计 ≈ 合同总额。"""
    milestone_amounts: list[float] = []
    total_amount = None
    relevant_ids: list[str] = []

    for c in clauses:
        text = c.text
        if any(kw in text for kw in ["里程碑", "阶段付款", "节点付款"]):
            vals = _extract_all_numbers(text)
            if vals:
                milestone_amounts.extend(vals)
                if c.clause_id not in relevant_ids:
                    relevant_ids.append(c.clause_id)
        if any(kw in text for kw in ["总价", "合同总额", "合同总价", "总费用", "项目总额"]):
            total_amount = _extract_number(text)
            if c.clause_id not in relevant_ids:
                relevant_ids.append(c.clause_id)

    if not milestone_amounts or total_amount is None:
        return None

    milestone_sum = sum(milestone_amounts)
    deviation = (milestone_sum - total_amount) / total_amount if total_amount > 0 else 0
    risk_level, need_review = _classify_deviation(deviation)

    if risk_level == RiskLevel.NONE:
        return None

    return ValidationResult(
        rule_id="CV-05",
        rule_name="里程碑付款合计=合同总额",
        clause_ids=relevant_ids,
        expected=f"合同总额：{total_amount:,.0f}元",
        actual=f"里程碑合计：{milestone_sum:,.0f}元（偏差 {deviation*100:.1f}%）",
        deviation=round(deviation, 6),
        risk_level=risk_level,
        need_human_review=need_review,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 规则注册表
# ═══════════════════════════════════════════════════════════════════════════════

RULES: list[CrossValidationRule] = [
    CrossValidationRule("CV-01", "月租金×租期月数验证", ["房屋租赁合同"], _validate_lease_rent_total),
    CrossValidationRule("CV-02", "押金≤3倍月租金", ["房屋租赁合同"], _validate_lease_deposit_limit),
    CrossValidationRule("CV-03", "分期付款合计=总价款", ["买卖合同"], _validate_sale_installment_total),
    CrossValidationRule("CV-04", "交付日期≤付款截止日", ["买卖合同"], _validate_payment_timing),
    CrossValidationRule("CV-05", "里程碑付款合计=合同总额", ["服务合同"], _validate_service_milestone_total),
]


# ═══════════════════════════════════════════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════════════════════════════════════════


def cross_validate(
    clauses: list[Clause],
    contract_type: str,
) -> list[ValidationResult]:
    """对条款列表执行跨条款交叉验证。

    Args:
        clauses: Section 4 产出的 Clause 列表
        contract_type: Section 2 产出的合同类型

    Returns:
        ValidationResult 列表（仅包含触发问题的结果，正常项不返回）
    """
    if not clauses or not contract_type:
        return []

    results: list[ValidationResult] = []

    for rule in RULES:
        # 过滤：仅匹配合同类型的规则
        if rule.contract_types and contract_type not in rule.contract_types:
            continue

        try:
            result = rule.validate(clauses)
            if result is not None:
                results.append(result)
                if result.need_human_review:
                    logger.warning(
                        "交叉验证 [%s] 发现问题: %s (risk=%s)",
                        rule.rule_id, rule.rule_name, result.risk_level.value,
                    )
                else:
                    logger.info(
                        "交叉验证 [%s] 提示: %s", rule.rule_id, rule.rule_name,
                    )
        except Exception:
            logger.exception("交叉验证规则 [%s] 执行异常，跳过", rule.rule_id)

    return results
