"""一致性分析测试（Section 8）。"""

from __future__ import annotations
import pytest
from contract_review.consistency import analyze_consistency, ConsistencyError
from contract_review.core.models import Clause, ClauseCategory, ContractMeta, RiskLevel


def _c(cid: str, text: str) -> Clause:
    return Clause(clause_id=cid, level=1, title="", text=text,
                  category=ClauseCategory.GENERAL, char_span=(0, len(text)))


class TestAmountConflicts:
    def test_different_amounts_conflict(self):
        clauses = [
            _c("1", "月租金为人民币5,000元。"),
            _c("3", "月租金按6,000元计算。"),
        ]
        issues = analyze_consistency(clauses)
        amount_issues = [i for i in issues if i.issue_type == "amount_conflict"]
        assert len(amount_issues) >= 1
        assert amount_issues[0].risk_level == RiskLevel.FATAL

    def test_same_amount_no_conflict(self):
        clauses = [
            _c("1", "月租金为人民币5,000元。"),
            _c("3", "月租金5,000元。"),
        ]
        issues = analyze_consistency(clauses)
        amount_issues = [i for i in issues if i.issue_type == "amount_conflict"]
        assert len(amount_issues) == 0


class TestDateLogic:
    def test_start_after_end_flags(self):
        clauses = [
            _c("2", "租赁期限自2025年12月31日起。"),
            _c("2", "至2024年1月1日止。"),
        ]
        issues = analyze_consistency(clauses)
        date_issues = [i for i in issues if i.issue_type == "date_logic"]
        assert len(date_issues) >= 1

    def test_valid_dates_no_issue(self):
        clauses = [
            _c("2", "自2024年1月1日起至2026年12月31日止。"),
        ]
        issues = analyze_consistency(clauses)
        date_issues = [i for i in issues if i.issue_type == "date_logic"]
        assert len(date_issues) == 0


class TestPartyConsistency:
    def test_party_not_in_signature(self):
        clauses = [
            _c("1", "合同标的为XX项目。"),
            _c("10", "甲方签章：北京XX公司"),
        ]
        meta = ContractMeta(contract_type="房屋租赁合同", parties=["北京XX公司", "上海YY公司"])
        issues = analyze_consistency(clauses, contract_meta=meta)
        party = [i for i in issues if i.issue_type == "party_mismatch"]
        assert len(party) >= 1

    def test_all_parties_in_signature(self):
        clauses = [
            _c("1", "合同标的为XX项目。"),
            _c("10", "甲方签章：北京XX公司\n乙方签章：上海YY公司"),
        ]
        meta = ContractMeta(contract_type="房屋租赁合同", parties=["北京XX公司", "上海YY公司"])
        issues = analyze_consistency(clauses, contract_meta=meta)
        party = [i for i in issues if i.issue_type == "party_mismatch"]
        assert len(party) == 0


class TestEdgeCases:
    def test_single_clause_no_issues(self):
        assert analyze_consistency([_c("1", "")]) == []

    def test_empty_clauses(self):
        assert analyze_consistency([]) == []

    def test_error_importable(self):
        exc = ConsistencyError(detail="测试", hint="提示")
        assert exc.detail == "测试"
