"""合规检查测试（Section 7 验证）。

覆盖: 确定性规则引擎（租赁期限/定金上限/利率/试用期）、
必备条款检查、规则匹配过滤、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.compliance import (
    ComplianceError,
    check_essential_clauses,
    run_rules,
)
from contract_review.core.models import (
    Clause,
    ClauseCategory,
    ContractMeta,
    ReviewFinding,
    RiskLevel,
    Stance,
)


def _make_clause(clause_id: str, text: str) -> Clause:
    return Clause(clause_id=clause_id, level=1, title="", text=text,
                  category=ClauseCategory.GENERAL, char_span=(0, len(text)))


# ═══════════════════════════════════════════════════════════════════════════════
# R001：租赁期限上限
# ═══════════════════════════════════════════════════════════════════════════════


class TestLeaseTermLimit:
    def test_term_within_limit_passes(self):
        """租赁期限 3 年 → 合规。"""
        clauses = [_make_clause("1", "租赁期限为3年。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="房屋租赁合同"))
        r001 = [f for f in findings if "租赁期限" in f.checkpoint]
        assert len(r001) == 0

    def test_term_exceeds_limit_flags(self):
        """租赁期限 25 年 → FATAL。"""
        clauses = [_make_clause("1", "租赁期限为25年。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="房屋租赁合同"))
        r001 = [f for f in findings if "租赁期限" in f.checkpoint]
        assert len(r001) == 1
        assert r001[0].risk_level == RiskLevel.FATAL

    def test_term_exactly_20_years_passes(self):
        """刚好 20 年 → 合规。"""
        clauses = [_make_clause("1", "租赁期限为20年。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="房屋租赁合同"))
        r001 = [f for f in findings if "租赁期限" in f.checkpoint]
        assert len(r001) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# R002：定金上限
# ═══════════════════════════════════════════════════════════════════════════════


class TestDepositLimit:
    def test_deposit_within_limit_passes(self):
        """定金 10% → 合规。"""
        clauses = [_make_clause("1", "定金为人民币10,000元。")]
        meta = ContractMeta(contract_type="房屋租赁合同", total_amount=200000.0)
        findings = run_rules(clauses, contract_meta=meta)
        r002 = [f for f in findings if "定金" in f.checkpoint]
        assert len(r002) == 0

    def test_deposit_exceeds_limit_flags(self):
        """定金 30% → FATAL。"""
        clauses = [_make_clause("1", "定金为人民币60,000元。")]
        meta = ContractMeta(contract_type="房屋租赁合同", total_amount=100000.0)
        findings = run_rules(clauses, contract_meta=meta)
        r002 = [f for f in findings if "定金" in f.checkpoint]
        assert len(r002) == 1
        assert r002[0].risk_level == RiskLevel.FATAL

    def test_no_deposit_clause_skips(self):
        """无定金条款 → 跳过。"""
        clauses = [_make_clause("1", "违约金为人民币10,000元。")]
        meta = ContractMeta(contract_type="房屋租赁合同", total_amount=100000.0)
        findings = run_rules(clauses, contract_meta=meta)
        r002 = [f for f in findings if "定金" in f.checkpoint]
        assert len(r002) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# R004：借款利率
# ═══════════════════════════════════════════════════════════════════════════════


class TestInterestRate:
    def test_rate_within_limit_passes(self):
        """利率 10% → 合规。"""
        clauses = [_make_clause("1", "年利率为10%。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="借款合同"))
        r004 = [f for f in findings if "利率" in f.checkpoint]
        assert len(r004) == 0

    def test_rate_exceeds_limit_flags(self):
        """利率 24% → FATAL（R004 + R031 两条规则同时触发）。"""
        clauses = [_make_clause("1", "年利率为24%。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="借款合同"))
        rate_rules = [f for f in findings if "利率" in f.checkpoint]
        assert len(rate_rules) == 2  # R004 高利贷 + R031 逾期利率


# ═══════════════════════════════════════════════════════════════════════════════
# R005：试用期上限
# ═══════════════════════════════════════════════════════════════════════════════


class TestLaborProbation:
    def test_probation_within_limit_passes(self):
        """3 年合同试用期 3 个月 → 合规。"""
        clauses = [_make_clause("1", "合同期限为3年。试用期为3个月。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="劳动合同"))
        r005 = [f for f in findings if "试用期" in f.checkpoint]
        assert len(r005) == 0

    def test_probation_exceeds_limit_flags(self):
        """1 年合同试用期 3 个月 → HIGH（上限 2 个月）。"""
        clauses = [_make_clause("1", "合同期限为1年。试用期为3个月。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="劳动合同"))
        r005 = [f for f in findings if "试用期" in f.checkpoint]
        assert len(r005) == 1
        assert r005[0].risk_level == RiskLevel.HIGH


# ═══════════════════════════════════════════════════════════════════════════════
# 规则匹配过滤
# ═══════════════════════════════════════════════════════════════════════════════


class TestRuleFiltering:
    def test_lease_rules_not_on_labor(self):
        """租赁规则不应在劳动合同上触发。"""
        clauses = [_make_clause("1", "租赁期限为25年。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="劳动合同"))
        assert len(findings) == 0

    def test_generic_type_skips(self):
        clauses = [_make_clause("1", "租赁期限为25年。")]
        findings = run_rules(clauses, contract_meta=ContractMeta(contract_type="通用合同"))
        assert len(findings) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# 必备条款检查
# ═══════════════════════════════════════════════════════════════════════════════


class TestEssentialClauses:
    def test_complete_contract_no_missing(self):
        """条款齐全 → 无缺失报出。"""
        clauses = [
            _make_clause("1", "甲方：张三。乙方：李四。标的：北京市朝阳区房屋，数量：一套。"),
            _make_clause("2", "租期3年，月租金5,000元。"),
            _make_clause("3", "违约责任：违约方赔偿对方损失。"),
            _make_clause("4", "争议解决：提交北京仲裁委员会。"),
        ]
        findings = check_essential_clauses(
            clauses, contract_meta=ContractMeta(contract_type="房屋租赁合同"),
        )
        assert len(findings) == 0

    def test_missing_clause_flagged(self):
        """缺少争议解决条款 → 报出。"""
        clauses = [
            _make_clause("1", "甲方：张三。乙方：李四。"),
            _make_clause("2", "租期3年。违约责任：违约赔偿。"),
        ]
        findings = check_essential_clauses(
            clauses, contract_meta=ContractMeta(contract_type="房屋租赁合同"),
        )
        assert len(findings) >= 1
        assert any("争议" in f.checkpoint for f in findings)


# ═══════════════════════════════════════════════════════════════════════════════
# 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    def test_pipeline_chunk_compliance(self, sample_docx_path):
        """Section 1 → 4 → 7 全链路。"""
        from contract_review.chunking import chunk_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        clauses = chunk_contract(import_result)
        findings = run_rules(
            clauses,
            contract_meta=ContractMeta(contract_type="房屋租赁合同"),
        )
        assert isinstance(findings, list)

    def test_pipeline_full(self, sample_docx_path):
        """Section 1 → 2 → 4 → 7 全链路。"""
        from contract_review.chunking import chunk_contract
        from contract_review.classification import classify_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        contract_meta = classify_contract(import_result)
        clauses = chunk_contract(import_result, contract_meta=contract_meta)
        findings = run_rules(clauses, contract_meta=contract_meta)
        essential = check_essential_clauses(clauses, contract_meta)
        assert isinstance(findings, list)
        assert isinstance(essential, list)


# ═══════════════════════════════════════════════════════════════════════════════
# 边界情况
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    def test_empty_clauses(self):
        findings = run_rules([], contract_meta=ContractMeta(contract_type="房屋租赁合同"))
        assert findings == []

    def test_no_contract_type(self):
        clauses = [_make_clause("1", "租赁期限25年。")]
        findings = run_rules(clauses)
        assert findings == []

    def test_compliance_error_importable(self):
        exc = ComplianceError(detail="测试", hint="提示")
        assert exc.detail == "测试"

    def test_findings_sorted_by_severity(self):
        """违规项应按严重程度排序。"""
        clauses = [
            _make_clause("1", "租赁期限为25年。"),
            _make_clause("2", "定金为人民币60,000元。"),
        ]
        meta = ContractMeta(contract_type="房屋租赁合同", total_amount=100000.0)
        findings = run_rules(clauses, contract_meta=meta)
        # 致命应排在前面
        if len(findings) >= 2:
            severity = {"致命": 0, "高风险": 1, "提示": 2}
            assert severity[findings[0].risk_level.value] <= severity[findings[1].risk_level.value]
