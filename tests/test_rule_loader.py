"""YAML 规则加载器测试（Section 7.2.1）。"""

from __future__ import annotations
from pathlib import Path
import pytest
from contract_review.compliance.rule_loader import load_rules_from_yaml
from contract_review.compliance.rule_engine import _get_all_rules, run_rules
from contract_review.core.models import Clause, ClauseCategory, ContractMeta


def _c(cid: str, text: str) -> Clause:
    return Clause(clause_id=cid, level=1, title="", text=text,
                  category=ClauseCategory.GENERAL, char_span=(0, len(text)))


class TestYamlLoading:
    def test_loads_lease_rules(self):
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        lease_rules = [r for r in rules if "房屋租赁合同" in r.contract_types]
        assert len(lease_rules) >= 3  # R001, R002, R003, R006

    def test_loads_labor_rules(self):
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        labor_rules = [r for r in rules if "劳动合同" in r.contract_types]
        assert len(labor_rules) >= 3

    def test_nonexistent_dir_returns_empty(self):
        rules = load_rules_from_yaml("/nonexistent/path/rules")
        assert rules == []


class TestYamlRuleExecution:
    def test_lease_term_limit_from_yaml(self):
        """YAML 规则 R001 应正常执行。"""
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        r001 = [r for r in rules if r.rule_id == "R001"][0]
        clause = _c("1", "租赁期限为25年。")
        result = r001.check(clause, {"is_ocr": False})
        assert result is not None
        assert "25" in result.reason or "300" in result.reason

    def test_deposit_ratio_from_yaml(self):
        """YAML 规则 R002 应检测定金超标。"""
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        r002 = [r for r in rules if r.rule_id == "R002" and "房屋租赁合同" in r.contract_types][0]
        clause = _c("1", "定金为人民币60,000元。")
        result = r002.check(clause, {"total_amount": 100000.0})
        assert result is not None

    def test_interest_limit_from_yaml(self):
        """YAML 规则 R004 应检测高利率。"""
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        r004 = [r for r in rules if r.rule_id == "R004"][0]
        clause = _c("1", "年利率为24%。")
        result = r004.check(clause, {})
        assert result is not None


class TestRuleIntegration:
    def test_run_rules_includes_yaml(self):
        """run_rules 应同时使用硬编码和 YAML 规则。"""
        clauses = [
            _c("1", "租赁期限为25年。"),
            _c("2", "定金为人民币60,000元。"),
        ]
        meta = ContractMeta(contract_type="房屋租赁合同", total_amount=100000.0)
        findings = run_rules(clauses, contract_meta=meta)
        # 至少应检测到租赁期限超标
        assert len(findings) >= 2

    def test_run_rules_with_yaml_labor(self):
        """劳动合同 YAML 规则应生效。"""
        clauses = [
            _c("1", "合同期限为1年。试用期为3个月。"),
        ]
        meta = ContractMeta(contract_type="劳动合同")
        findings = run_rules(clauses, contract_meta=meta)
        # R005 试用期超标应触发
        prob_findings = [f for f in findings if "试用期" in f.checkpoint]
        assert len(prob_findings) >= 1


class TestYamlStructure:
    def test_all_rules_have_ids(self):
        """每条 YAML 规则应有 ID、描述和出处（跨合同类型共享 ID 是合法的）。"""
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        assert len(rules) >= 10
        for r in rules:
            assert r.rule_id
            assert r.description
            assert r.source

    def test_all_rules_have_contract_types(self):
        """每条规则应关联合同类型。"""
        rules_dir = Path(__file__).parent.parent / "rules"
        rules = load_rules_from_yaml(rules_dir)
        for r in rules:
            assert len(r.contract_types) >= 1
