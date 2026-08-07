"""条款解析与交叉验证测试（Section 5 验证）。

覆盖: 交叉验证规则（租金/押金/分期/交付日期/里程碑）、
偏差分级、规则匹配过滤、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.core.models import (
    Clause,
    ClauseCategory,
    ContractMeta,
    RiskLevel,
    ValidationResult,
)
from contract_review.parsing import (
    ParsingError,
    cross_validate,
    parse_clauses,
    validate_clauses,
)


# ── 辅助 ──────────────────────────────────────────────────────────────────────


def _make_clause(
    clause_id: str,
    text: str,
    category: ClauseCategory = ClauseCategory.GENERAL,
) -> Clause:
    return Clause(
        clause_id=clause_id,
        level=1,
        title="",
        text=text,
        category=category,
        char_span=(0, len(text)),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# CV-01：月租金 × 月数验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestLeaseRentTotal:
    """租赁合同租金总额验证。"""

    def test_detects_rent_and_term(self):
        clauses = [
            _make_clause("1", "月租金为人民币5,000元。"),
            _make_clause("2", "租赁期限自2024年1月1日起至2026年12月31日止，共计3年。"),
        ]
        results = cross_validate(clauses, "房屋租赁合同")
        cv01 = [r for r in results if r.rule_id == "CV-01"]
        assert len(cv01) == 1
        assert "月租金" in cv01[0].expected

    def test_missing_rent_skips(self):
        """缺月租金 → 跳过 CV-01。"""
        clauses = [
            _make_clause("1", "租赁期限为3年。"),
        ]
        results = cross_validate(clauses, "房屋租赁合同")
        cv01 = [r for r in results if r.rule_id == "CV-01"]
        assert len(cv01) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# CV-02：押金 ≤ 3 × 月租金
# ═══════════════════════════════════════════════════════════════════════════════


class TestLeaseDepositLimit:
    """押金上限验证。"""

    def test_deposit_exceeds_limit(self):
        """押金超过 3 倍月租金 → 高风险。"""
        clauses = [
            _make_clause("1", "月租金5,000元。"),
            _make_clause("2", "押金为人民币30,000元。"),
        ]
        results = cross_validate(clauses, "房屋租赁合同")
        cv02 = [r for r in results if r.rule_id == "CV-02"]
        assert len(cv02) == 1
        assert cv02[0].need_human_review is True

    def test_deposit_within_limit_skips(self):
        """押金 ≤ 3 倍月租金 → 不报出。"""
        clauses = [
            _make_clause("1", "月租金5,000元。"),
            _make_clause("2", "押金为人民币10,000元。"),
        ]
        results = cross_validate(clauses, "房屋租赁合同")
        cv02 = [r for r in results if r.rule_id == "CV-02"]
        assert len(cv02) == 0  # 偏差在可忽略范围

    def test_deposit_way_over_limit(self):
        """押金远超上限 → FATAL。"""
        clauses = [
            _make_clause("1", "月租金5,000元。"),
            _make_clause("2", "押金为人民币50,000元。"),
        ]
        results = cross_validate(clauses, "房屋租赁合同")
        cv02 = [r for r in results if r.rule_id == "CV-02"]
        assert len(cv02) == 1
        assert cv02[0].risk_level == RiskLevel.FATAL


# ═══════════════════════════════════════════════════════════════════════════════
# CV-03：分期付款合计 = 总价款
# ═══════════════════════════════════════════════════════════════════════════════


class TestSaleInstallment:
    """买卖合同分期验证。"""

    def test_installment_matches_total(self):
        """分期合计 = 总价款 → 不报出。"""
        clauses = [
            _make_clause("1", "总价款为人民币300,000元。"),
            _make_clause("2", "首付款150,000元。"),
            _make_clause("3", "第二期付款150,000元。"),
        ]
        results = cross_validate(clauses, "买卖合同")
        cv03 = [r for r in results if r.rule_id == "CV-03"]
        assert len(cv03) == 0  # 匹配，不报出

    def test_installment_mismatch_flagged(self):
        """分期合计 ≠ 总价款 → 报出。"""
        clauses = [
            _make_clause("1", "总价款为人民币300,000元。"),
            _make_clause("2", "首付款100,000元。"),
            _make_clause("3", "第二期付款100,000元。"),
        ]
        results = cross_validate(clauses, "买卖合同")
        cv03 = [r for r in results if r.rule_id == "CV-03"]
        assert len(cv03) == 1


# ═══════════════════════════════════════════════════════════════════════════════
# CV-04：交付日期 ≤ 付款截止日
# ═══════════════════════════════════════════════════════════════════════════════


class TestPaymentTiming:
    """付款时序验证。"""

    def test_delivery_before_payment_ok(self):
        """先交货后付款 → 不报出。"""
        clauses = [
            _make_clause("1", "交付日期：2024年6月1日。"),
            _make_clause("2", "付款截止日：2024年12月31日。"),
        ]
        results = cross_validate(clauses, "买卖合同")
        cv04 = [r for r in results if r.rule_id == "CV-04"]
        assert len(cv04) == 0

    def test_payment_before_delivery_flagged(self):
        """先付款后交货 → 标记。"""
        clauses = [
            _make_clause("1", "交付日期：2024年12月31日。"),
            _make_clause("2", "付款截止日：2024年6月1日。"),
        ]
        results = cross_validate(clauses, "买卖合同")
        cv04 = [r for r in results if r.rule_id == "CV-04"]
        assert len(cv04) == 1
        assert cv04[0].risk_level == RiskLevel.FATAL


# ═══════════════════════════════════════════════════════════════════════════════
# CV-05：里程碑付款合计 = 合同总额
# ═══════════════════════════════════════════════════════════════════════════════


class TestMilestoneTotal:
    """服务合同里程碑验证。"""

    def test_milestone_matches_total(self):
        """里程碑合计 = 合同总额 → 不报出。"""
        clauses = [
            _make_clause("1", "项目总额为人民币500,000元。"),
            _make_clause("2", "里程碑一付款200,000元，里程碑二付款300,000元。"),
        ]
        results = cross_validate(clauses, "服务合同")
        cv05 = [r for r in results if r.rule_id == "CV-05"]
        assert len(cv05) == 0

    def test_milestone_mismatch_flagged(self):
        """里程碑合计 ≠ 合同总额 → 报出。"""
        clauses = [
            _make_clause("1", "项目总额为人民币500,000元。"),
            _make_clause("2", "里程碑一付款100,000元，里程碑二付款200,000元。"),
        ]
        results = cross_validate(clauses, "服务合同")
        cv05 = [r for r in results if r.rule_id == "CV-05"]
        assert len(cv05) == 1


# ═══════════════════════════════════════════════════════════════════════════════
# 规则匹配过滤
# ═══════════════════════════════════════════════════════════════════════════════


class TestRuleFiltering:
    """规则按合同类型过滤。"""

    def test_lease_rules_not_applied_to_labor(self):
        """租赁规则不应在劳动合同上执行。"""
        clauses = [
            _make_clause("1", "月租金5,000元。押金15,000元。"),
        ]
        results = cross_validate(clauses, "劳动合同")
        assert len(results) == 0

    def test_generic_type_skips_all(self):
        """通用合同 → 跳过所有规则。"""
        clauses = [
            _make_clause("1", "月租金5,000元。押金50,000元。"),
        ]
        results = cross_validate(clauses, "通用合同")
        assert len(results) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# 主入口 validate_clauses
# ═══════════════════════════════════════════════════════════════════════════════


class TestValidateClauses:
    """validate_clauses 主入口测试。"""

    def test_returns_validation_results(self):
        clauses = [
            _make_clause("1", "月租金5,000元。"),
            _make_clause("2", "押金50,000元。"),
        ]
        meta = ContractMeta(contract_type="房屋租赁合同")
        results = validate_clauses(clauses, contract_meta=meta)
        assert len(results) >= 1
        assert all(isinstance(r, ValidationResult) for r in results)

    def test_no_contract_type_skips(self):
        """无合同类型 → 跳过验证。"""
        clauses = [
            _make_clause("1", "月租金5,000元。"),
        ]
        results = validate_clauses(clauses)
        assert results == []

    def test_empty_clauses(self):
        """空条款列表 → 空结果。"""
        results = validate_clauses([], contract_meta=ContractMeta(contract_type="房屋租赁合同"))
        assert results == []


# ═══════════════════════════════════════════════════════════════════════════════
# LLM 抽取占位
# ═══════════════════════════════════════════════════════════════════════════════


class TestParseClauses:
    """LLM 抽取占位测试。"""

    def test_placeholder_returns_empty(self):
        """当前应返回空列表。"""
        clauses = [_make_clause("1", "月租金5,000元。")]
        result = parse_clauses(clauses)
        assert result == []

    def test_empty_input(self):
        assert parse_clauses([]) == []


# ═══════════════════════════════════════════════════════════════════════════════
# 偏差分级
# ═══════════════════════════════════════════════════════════════════════════════


class TestDeviationClassification:
    """偏差分级逻辑。"""

    def test_tiny_deviation_ignored(self):
        """≤ 0.1% 偏差 → 不触发。"""
        clauses = [
            _make_clause("1", "总价款300,000元。"),
            _make_clause("2", "首付款150,300元。"),  # 0.1%
            _make_clause("3", "第二期款150,000元。"),
        ]
        results = cross_validate(clauses, "买卖合同")
        cv03 = [r for r in results if r.rule_id == "CV-03"]
        # 分期合计 150300+150000=300300，与300000偏差0.1%
        # 1%以内 == WARNING但need_review=False
        # Actually 300300-300000=300, 300/300000=0.001=0.1%, within IGNORE
        assert len(cv03) == 0  # 偏差 ≤ 0.1% → 忽略

    def test_large_deviation_fatal(self):
        """> 10% 偏差 → FATAL。"""
        clauses = [
            _make_clause("1", "总价款300,000元。"),
            _make_clause("2", "首付款100,000元。"),
            _make_clause("3", "第二期款100,000元。"),
        ]
        results = cross_validate(clauses, "买卖合同")
        cv03 = [r for r in results if r.rule_id == "CV-03"]
        assert len(cv03) == 1
        assert cv03[0].risk_level == RiskLevel.FATAL
        assert cv03[0].need_human_review is True


# ═══════════════════════════════════════════════════════════════════════════════
# 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    """端到端链路。"""

    def test_pipeline_chunk_validate(self, sample_docx_path):
        """Section 1 → 4 → 5 全链路。"""
        from contract_review.chunking import chunk_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        clauses = chunk_contract(import_result)
        results = validate_clauses(
            clauses,
            contract_meta=ContractMeta(contract_type="房屋租赁合同"),
        )
        # 房屋租赁合同应有交叉验证结果
        assert isinstance(results, list)

    def test_pipeline_classify_chunk_validate(self, sample_docx_path):
        """Section 1 → 2 → 4 → 5 全链路。"""
        from contract_review.chunking import chunk_contract
        from contract_review.classification import classify_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        contract_meta = classify_contract(import_result)
        clauses = chunk_contract(import_result, contract_meta=contract_meta)
        results = validate_clauses(clauses, contract_meta=contract_meta)

        assert isinstance(results, list)


# ═══════════════════════════════════════════════════════════════════════════════
# 边界情况
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """边界与错误处理。"""

    def test_parsing_error_importable(self):
        exc = ParsingError(detail="测试", hint="提示")
        assert exc.detail == "测试"
        assert exc.error_level.value == "WARNING"

    def test_no_numeric_values(self):
        """无数值的条款 → 无结果。"""
        clauses = [
            _make_clause("1", "双方经友好协商达成协议。"),
        ]
        results = cross_validate(clauses, "房屋租赁合同")
        assert results == []
