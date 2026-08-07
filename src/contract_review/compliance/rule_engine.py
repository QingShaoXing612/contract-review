"""确定性规则引擎（Section 7.2）。

对每个条款逐条运行适用规则，输出 ReviewFinding 列表。
0 幻觉——所有检查均为确定性计算。
"""

from __future__ import annotations

import logging

from ..core.models import Clause, ContractMeta, ReviewFinding, RiskLevel, Stance
from .exceptions import ComplianceError
from .rule_loader import load_rules_from_yaml
from .rules import RULES as HARDCODED_RULES

logger = logging.getLogger(__name__)

# 模块加载时自动合并 YAML 规则
_YAML_RULES: list = []
try:
    _YAML_RULES = load_rules_from_yaml()
    if _YAML_RULES:
        logger.info("YAML 规则加载成功: %d 条", len(_YAML_RULES))
except Exception:
    logger.warning("YAML 规则加载失败，仅使用硬编码规则")


def _get_all_rules() -> list:
    """获取全部规则。YAML 规则优先于同 ID + 同合同类型的硬编码规则。"""
    merged: list = []
    # 先收集 YAML 规则的 (rule_id, contract_type) 对
    yaml_covered: set[tuple[str, str]] = set()
    for r in _YAML_RULES:
        for ct in r.contract_types:
            yaml_covered.add((r.rule_id, ct))
    # YAML 规则全部加入
    merged.extend(_YAML_RULES)
    # 硬编码规则仅当未被 YAML 同 ID + 同类型覆盖时加入
    for r in HARDCODED_RULES:
        covered = all((r.rule_id, ct) in yaml_covered for ct in r.contract_types)
        if not covered:
            merged.append(r)
    return merged


def run_rules(
    clauses: list[Clause],
    *,
    contract_meta: ContractMeta | None = None,
    stance: Stance = Stance.NEUTRAL,
) -> list[ReviewFinding]:
    """对条款列表逐条运行确定性合规规则。

    Args:
        clauses: Section 4 产出的 Clause 列表
        contract_meta: Section 2 产出的 ContractMeta
        stance: 审查立场，注入规则上下文（Section 0.2）

    Returns:
        ReviewFinding 列表（仅包含违规/提示项，合规项不返回）
    """
    if not clauses:
        return []

    contract_type = contract_meta.contract_type if contract_meta else ""
    if not contract_type or contract_type == "通用合同":
        logger.info("合同类型未知或通用，跳过确定性规则检查")
        return []

    # 构建规则上下文（stance 由调用方显式传入）
    context = {
        "contract_type": contract_type,
        "stance": stance,
        "total_amount": contract_meta.total_amount if contract_meta else None,
        "is_ocr": False,
        "parties": contract_meta.parties if contract_meta else [],
    }

    # 筛选适用规则（硬编码 + YAML）
    all_rules = _get_all_rules()
    applicable_rules = [r for r in all_rules if contract_type in r.contract_types]
    if not applicable_rules:
        logger.info("合同类型 [%s] 无适用规则", contract_type)
        return []

    findings: list[ReviewFinding] = []

    for rule in applicable_rules:
        for clause in clauses:
            if clause.clause_id == "PREAMBLE":
                continue
            try:
                finding = rule.check(clause, context)
                if finding is not None:
                    findings.append(finding)
                    level = finding.risk_level.value
                    logger.info(
                        "[%s] %s → %s: %s",
                        rule.rule_id, clause.clause_id, level, finding.reason[:80],
                    )
            except Exception:
                logger.exception(
                    "规则 [%s] 对条款 %s 执行异常，跳过", rule.rule_id, clause.clause_id,
                )

    # 按风险等级排序：致命 > 高风险 > 提示
    severity_order = {"致命": 0, "高风险": 1, "提示": 2, "无": 3}
    findings.sort(key=lambda f: severity_order.get(f.risk_level.value, 99))

    logger.info(
        "规则引擎完成: %d 项违规 | contract_type=%s | %d 条规则覆盖 %d 条条款",
        len(findings), contract_type, len(applicable_rules), len(clauses),
    )

    return findings


def check_essential_clauses(
    clauses: list[Clause],
    contract_meta: ContractMeta | None = None,
) -> list[ReviewFinding]:
    """检查合同是否缺少法律规定的必备条款。

    必备条款清单（民法典第470条 + 各合同类型特殊要求）。
    """
    contract_type = contract_meta.contract_type if contract_meta else ""
    if not contract_type:
        return []

    # 通用必备条款（民法典第470条——适用于买卖合同、租赁合同等民事合同）
    essential_keywords = {
        "当事人信息": ["甲方", "乙方", "当事人", "主体"],
        "标的": ["标的", "租赁物", "买卖标的", "服务内容", "项目"],
        "数量": ["数量", "面积", "规模"],
        "履行期限": ["期限", "租期", "有效期", "履行期限", "合同期限"],
        "违约责任": ["违约", "赔偿", "违约金"],
        "争议解决": ["仲裁", "诉讼", "争议解决", "管辖"],
    }

    # 合同类型特殊必备条款（覆盖/替换通用条款）
    type_specific: dict[str, dict[str, list[str]]] = {
        "房屋租赁合同": {
            "租赁物信息": ["租赁物", "房屋", "出租"],
            "租金": ["租金", "月租"],
        },
        "劳动合同": {
            "合同期限": ["合同期限", "劳动合同期限", "期限", "有效期"],
            "工作内容": ["工作内容", "岗位", "从事", "职位", "职责", "工种", "部门"],
            "工作地点": ["工作地点", "工作地址", "上班地点", "工作场所", "公司地址"],
            "工作时间和休息休假": ["工作时间", "休息", "休假", "作息", "上下班", "考勤"],
            "劳动报酬": ["工资", "报酬", "薪酬", "待遇", "薪资", "月薪", "年薪", "劳动报酬"],
            "社会保险": ["社保", "五险一金", "社会保险", "保险", "公积金", "住房公积金"],
            "劳动保护": ["劳动保护", "劳动条件", "职业危害", "安全", "职业病"],
        },
    }

    # 劳动合同使用劳动合同法第17条的必备条款，不适用民法典470条的通用条款
    if contract_type == "劳动合同":
        all_keywords = type_specific.get("劳动合同", {})
    else:
        all_keywords = dict(essential_keywords)
        if contract_type in type_specific:
            all_keywords.update(type_specific[contract_type])

    findings: list[ReviewFinding] = []
    full_text = " ".join(c.text for c in clauses)

    for item_name, keywords in all_keywords.items():
        if not any(kw in full_text for kw in keywords):
            findings.append(ReviewFinding(
                clause_id="",
                checkpoint=f"必备条款检查：{item_name}",
                stance=Stance.NEUTRAL,
                risk_level=RiskLevel.WARNING,  # 提示而非致命——可能在其他文件中或引用主合同
                reason=f"未检测到必备条款「{item_name}」的明确约定（可能在其他文件中或被主合同引用）",
                suggestion=f"建议确认 {item_name} 是否已在主合同或附件中约定",
                confidence=0.5,  # 降低置信度——不确定性高
                need_human_review=True,
            ))

    return findings
