"""YAML 规则加载器（Section 7.2.1）。

从 rules/ 目录加载 YAML 规则配置，转换为 ComplianceRule 对象。
法律修订时更新 YAML → 热加载，无需重新部署。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

from ..core.models import RiskLevel
from .rules import ComplianceRule

logger = logging.getLogger(__name__)

# 默认规则目录（相对于项目根目录）
DEFAULT_RULES_DIR = Path(__file__).parent.parent.parent.parent / "rules"


def load_rules_from_yaml(rules_dir: str | Path | None = None) -> list[ComplianceRule]:
    """从 YAML 文件加载合规规则。

    Args:
        rules_dir: 规则 YAML 文件目录，默认为项目根目录下的 rules/

    Returns:
        ComplianceRule 列表
    """
    if rules_dir is None:
        rules_dir = DEFAULT_RULES_DIR

    rules_dir = Path(rules_dir)
    if not rules_dir.exists():
        logger.warning("规则目录不存在: %s", rules_dir)
        return []

    rules: list[ComplianceRule] = []
    yaml_files = sorted(rules_dir.glob("*.yaml")) + sorted(rules_dir.glob("*.yml"))

    for yaml_path in yaml_files:
        try:
            loaded = _load_single_file(yaml_path)
            rules.extend(loaded)
            logger.info("加载规则文件: %s (%d 条规则)", yaml_path.name, len(loaded))
        except Exception:
            logger.exception("加载规则文件失败: %s", yaml_path)

    return rules


def _load_single_file(yaml_path: Path) -> list[ComplianceRule]:
    """加载单个 YAML 规则文件。"""
    with open(yaml_path, encoding="utf-8") as f:
        data: dict[str, Any] = yaml.safe_load(f)

    if not data or "rules" not in data:
        return []

    contract_type = data.get("contract_type", "")
    if not contract_type:
        logger.warning("规则文件缺少 contract_type: %s", yaml_path)
        return []

    rules: list[ComplianceRule] = []
    for entry in data["rules"]:
        rule = _parse_rule_entry(entry, contract_type)
        if rule:
            rules.append(rule)

    return rules


def _parse_rule_entry(entry: dict[str, Any], contract_type: str) -> ComplianceRule | None:
    """将 YAML 规则条目转换为 ComplianceRule。"""
    rule_id = entry.get("id", "")
    if not rule_id:
        return None

    description = entry.get("description", "")
    source = entry.get("source", "")
    effective_date = entry.get("effective_date", "")
    invalid_date = entry.get("invalid_date", "")
    operator = entry.get("operator", "")
    field = entry.get("field", "")
    on_violation_str = entry.get("on_violation", "高风险")
    ocr_behavior = entry.get("ocr_behavior", "soft")

    # 映射风险等级
    risk_map = {"致命": RiskLevel.FATAL, "高风险": RiskLevel.HIGH, "提示": RiskLevel.WARNING}
    on_violation = risk_map.get(on_violation_str, RiskLevel.HIGH)

    # 根据 operator 类型生成检查函数
    check_fn = _build_check_function(entry)

    return ComplianceRule(
        rule_id=rule_id,
        description=description,
        source=source,
        contract_types=[contract_type],
        check=check_fn,
        on_violation=on_violation,
        ocr_behavior=ocr_behavior,
    )


def _build_check_function(entry: dict[str, Any]):
    """根据 YAML 规则构造检查函数。"""
    import re
    from ..core.models import Clause, ReviewFinding, RiskLevel as RL, Stance

    operator = entry.get("operator", "")
    field = entry.get("field", "")
    description = entry.get("description", "")
    on_violation = entry.get("on_violation", "高风险")
    on_missing = entry.get("on_missing", "")
    ocr_behavior = entry.get("ocr_behavior", "soft")
    source = entry.get("source", "")

    risk_map = {"致命": RL.FATAL, "高风险": RL.HIGH, "提示": RL.WARNING}
    risk_level = risk_map.get(on_violation, RL.HIGH)

    if operator == "exists":
        # 检查条款是否存在（通过关键字匹配）
        def check(clause: Clause, context: dict) -> ReviewFinding | None:
            # 此规则在遍历所有条款后由引擎调用，不直接检查单个条款
            return None

    elif operator == "lte":
        value = entry.get("value", 0)
        value_unit = entry.get("value_unit", "")

        def check(clause: Clause, context: dict) -> ReviewFinding | None:
            text = clause.text
            years = re.search(r"(\d+)\s*年", text)
            months = re.search(r"(\d+)\s*个?\s*月", text)
            total = None
            if years:
                total = int(years.group(1)) * 12
            elif months:
                total = int(months.group(1))
            if total is None or total <= value:
                return None
            is_ocr = context.get("is_ocr", False)
            return ReviewFinding(
                clause_id=clause.clause_id,
                checkpoint=description,
                stance=context.get("stance", Stance.NEUTRAL),
                risk_level=risk_level,
                reason=f"{field}={total}{value_unit}，超过上限 {value}{value_unit}",
                suggestion=f"建议调整至 {value}{value_unit} 以内" if not is_ocr
                else "OCR 文本，请人工核实",
                confidence=0.4 if is_ocr else 1.0,
                need_human_review=is_ocr,
            )

    elif operator == "ratio_lte":
        max_ratio = entry.get("value", 0.2)
        cross_field = entry.get("cross_ref_field", "total_amount")

        def check(clause: Clause, context: dict) -> ReviewFinding | None:
            text = clause.text
            if "定金" not in text:
                return None
            m = re.search(r"(\d[\d,.]*)\s*万?\s*元", text)
            if not m:
                return None
            val = float(m.group(1).replace(",", ""))
            if "万" in m.group(0):
                val *= 10000
            total = context.get(cross_field)
            if total is None or total == 0 or val / total <= max_ratio:
                return None
            is_ocr = context.get("is_ocr", False)
            return ReviewFinding(
                clause_id=clause.clause_id,
                checkpoint=description,
                stance=context.get("stance", Stance.NEUTRAL),
                risk_level=risk_level,
                reason=f"定金 {val:,.0f} 元，占总额 {total:,.0f} 元的 {val/total*100:.1f}%，超过 {max_ratio*100:.0f}%",
                suggestion=f"超过 {max_ratio*100:.0f}% 部分不产生定金效力" if not is_ocr
                else "OCR 文本，请人工核实",
                confidence=0.4 if is_ocr else 1.0,
                need_human_review=is_ocr,
            )

    elif operator == "interest_limit":
        def check(clause: Clause, context: dict) -> ReviewFinding | None:
            text = clause.text
            m = re.search(r"(?:年利率|利率|利息).*?(\d+(?:\.\d+)?)\s*%", text)
            if not m:
                return None
            rate = float(m.group(1))
            if rate <= 14.8:
                return None
            return ReviewFinding(
                clause_id=clause.clause_id,
                checkpoint=description,
                stance=context.get("stance", Stance.NEUTRAL),
                risk_level=risk_level,
                reason=f"约定年利率 {rate}%，超过法定上限",
                suggestion="建议调整利率至法定上限以内",
                confidence=0.8,
                need_human_review=True,
            )

    elif operator == "probation_limit":
        def check(clause: Clause, context: dict) -> ReviewFinding | None:
            text = clause.text
            if "试用期" not in text:
                return None
            m = re.search(r"试用期.*?(\d+)\s*个?\s*月", text)
            if not m:
                return None
            prob = int(m.group(1))
            years = re.search(r"(\d+)\s*年", text)
            contract_years = int(years.group(1)) if years else 3
            limit = 1 if contract_years < 1 else (2 if contract_years < 3 else 6)
            if prob <= limit:
                return None
            return ReviewFinding(
                clause_id=clause.clause_id,
                checkpoint=description,
                stance=context.get("stance", Stance.NEUTRAL),
                risk_level=risk_level,
                reason=f"试用期 {prob} 个月，合同期限 {contract_years} 年，法定上限 {limit} 个月",
                suggestion=f"建议修改试用期为 {limit} 个月以内",
                confidence=1.0,
            )

    else:
        def check(clause: Clause, context: dict) -> ReviewFinding | None:
            return None

    return check
