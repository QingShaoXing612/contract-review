"""LLM 双轨校验单元测试 —— llm_reviewer / hallucination_check / conflict_detector。

不依赖实际 LLM API 调用（测试不需要 DEEPSEEK_API_KEY），
冲突检测和防幻觉校验为纯逻辑，可离线测试。
"""

from __future__ import annotations

import pytest

from contract_review.compliance.conflict_detector import ConflictReport, detect_conflicts
from contract_review.compliance.hallucination_check import has_hallucination


# ═══════════════════════════════════════════════════════════════════════════════
# 辅助
# ═══════════════════════════════════════════════════════════════════════════════


def _make_finding(
    clause_id: str = "1",
    checkpoint: str = "测试项",
    risk_level: str = "高风险",
    reason: str = "",
    law_refs: list | None = None,
    confidence: float = 0.8,
) -> "ReviewFinding":
    from contract_review.core.models import LegalReference, ReviewFinding, RiskLevel, Stance

    level_map = {"致命": RiskLevel.FATAL, "高风险": RiskLevel.HIGH, "提示": RiskLevel.WARNING}
    refs: list[LegalReference] = []
    if law_refs:
        for ref in law_refs:
            if isinstance(ref, dict):
                refs.append(LegalReference(text="", **ref))

    return ReviewFinding(
        clause_id=clause_id,
        checkpoint=checkpoint,
        stance=Stance.NEUTRAL,
        risk_level=level_map.get(risk_level, RiskLevel.HIGH),
        reason=reason,
        law_refs=refs,
        suggestion="",
        confidence=confidence,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 冲突检测
# ═══════════════════════════════════════════════════════════════════════════════


class TestConflictDetection:
    """双轨冲突检测。"""

    def test_empty_both(self):
        """两者都空 → 0 冲突。"""
        report = detect_conflicts([], [])
        assert report.rule_findings_count == 0
        assert report.llm_findings_count == 0
        assert report.has_conflict is False

    def test_rule_only(self):
        """仅有规则发现。"""
        rf = [_make_finding("1", "押金比例超标", "高风险")]
        report = detect_conflicts(rf, [])
        assert report.rule_findings_count == 1
        assert report.rule_only == 1
        assert len(report.merged_findings) == 1

    def test_llm_only(self):
        """仅有 LLM 发现。"""
        lf = [_make_finding("1", "租赁期限超过20年", "致命")]
        report = detect_conflicts([], lf)
        assert report.llm_findings_count == 1
        assert report.llm_only == 1

    def test_agreement_same_issue(self):
        """规则和 LLM 发现同一问题 → agreement。"""
        rf = [_make_finding("1", "租赁期限超过20年", "致命", reason="租期违反民法典第705条")]
        lf = [_make_finding("1", "租赁期限超限", "高风险", reason="租赁期限超过法定上限")]
        report = detect_conflicts(rf, lf)
        assert report.agreements >= 1
        assert report.contradictions == 0
        assert len(report.merged_findings) == 1  # 取置信度更高的

    def test_complement_different_topics(self):
        """不同 clause 的发现各自保留。"""
        rf = [_make_finding("1", "押金超标", "高风险")]
        lf = [_make_finding("2", "转租条款缺失", "提示")]
        report = detect_conflicts(rf, lf)
        assert report.rule_only == 1
        assert report.llm_only == 1
        assert len(report.merged_findings) == 2

    def test_contradiction_different_levels(self):
        """同一 clause 下规则说致命、LLM 说提示 → 矛盾。"""
        rf = [_make_finding("3", "违约金条款", "致命", reason="违约金超过法定上限")]
        lf = [_make_finding("3", "违约金条款", "提示", reason="违约金略高但合理")]
        report = detect_conflicts(rf, lf)
        assert report.contradictions >= 1
        assert report.has_conflict is True
        assert len(report.conflict_details) >= 1

    def test_multiple_findings_mixed(self):
        """混合场景：部分一致、部分互补。"""
        rf = [
            _make_finding("1", "押金超标", "高风险"),
            _make_finding("2", "租期超限", "致命"),
        ]
        lf = [
            _make_finding("2", "租期问题", "高风险"),  # 与 rf[1] 相关
            _make_finding("3", "维修义务不明确", "提示"),  # 独有
        ]
        report = detect_conflicts(rf, lf)
        assert report.agreements >= 1  # rf[1] + lf[0]
        assert report.rule_only >= 1  # rf[0]
        assert report.llm_only >= 1  # lf[1]
        assert len(report.merged_findings) == 3

    def test_merged_preserves_higher_confidence(self):
        """合并时保留置信度更高的 finding。"""
        rf = [_make_finding("1", "租金未明确", "提示", confidence=0.9)]
        lf = [_make_finding("1", "租金支付方式", "高风险", confidence=0.6)]
        report = detect_conflicts(rf, lf)
        assert report.agreements >= 1
        # 规则置信度 0.9 > LLM 0.6 → 保留规则的
        merged_checkpoints = {f.checkpoint for f in report.merged_findings}
        assert "租金未明确" in merged_checkpoints

    def test_conflict_report_structure(self):
        """验证 ConflictReport 结构完整。"""
        rf = [_make_finding("1", "测试A", "致命")]
        lf = [_make_finding("2", "测试B", "高风险")]
        report = detect_conflicts(rf, lf)
        assert isinstance(report, ConflictReport)
        assert report.rule_findings_count == 1
        assert report.llm_findings_count == 1
        assert isinstance(report.merged_findings, list)
        assert isinstance(report.conflict_details, list)


# ═══════════════════════════════════════════════════════════════════════════════
# 防幻觉校验（纯逻辑部分，不依赖 Milvus）
# ═══════════════════════════════════════════════════════════════════════════════


class TestHallucinationDetection:
    """防幻觉检测逻辑。"""

    def test_no_refs_no_hallucination(self):
        """无法条引用 → 不标记幻觉。"""
        f = _make_finding("1", "风险项", "高风险", law_refs=[])
        assert has_hallucination([f]) is False

    def test_low_confidence_with_refs(self):
        """低置信度 + 有法条引用 → 标记幻觉。"""
        f = _make_finding(
            "1", "风险项", "高风险",
            law_refs=[{"article_no": "第705条", "source": "民法典"}],
            confidence=0.3,
        )
        assert has_hallucination([f]) is True

    def test_high_confidence_with_refs(self):
        """高置信度 + 有法条引用 → 不标记幻觉。"""
        f = _make_finding(
            "1", "风险项", "高风险",
            law_refs=[{"article_no": "第705条", "source": "民法典"}],
            confidence=0.8,
        )
        assert has_hallucination([f]) is False

    def test_empty_findings(self):
        """空 findings → 无幻觉。"""
        assert has_hallucination([]) is False


# ═══════════════════════════════════════════════════════════════════════════════
# LLM Reviewer prompt 构造（不调用 API）
# ═══════════════════════════════════════════════════════════════════════════════


class TestLLMReviewerPrompt:
    """LLM 审查 prompt 构造。"""

    def test_format_clauses_truncation(self):
        """条款格式化 + 截断。"""
        from contract_review.compliance.llm_reviewer import _format_clauses
        from contract_review.core.models import Clause, ClauseCategory

        clauses = [
            Clause(clause_id="PREAMBLE", level=0, title="", text="合同头部信息",
                   category=ClauseCategory.GENERAL, char_span=(0, 6)),
            Clause(clause_id="1", level=1, title="第一条 租赁物",
                   text="租赁物描述" * 100, category=ClauseCategory.GENERAL,
                   char_span=(6, 200)),
        ]
        formatted = _format_clauses(clauses, max_clauses=10)
        assert "合同头部信息" in formatted
        assert "第一条 租赁物" in formatted
        # 长文本应被截断
        assert len(formatted) < 2000  # 远小于原始 800+ chars

    def test_format_meta(self):
        """合同元信息格式化。"""
        from contract_review.compliance.llm_reviewer import _format_meta
        from contract_review.core.models import ContractMeta

        cm = ContractMeta(
            contract_type="房屋租赁合同",
            parties=["张三", "李四"],
            total_amount=50000.0,
            term="3年",
        )
        result = _format_meta(cm)
        assert "房屋租赁合同" in result
        assert "张三" in result
        assert "50,000" in result

    def test_empty_clauses(self):
        """空条款列表 → 空结果。"""
        from contract_review.compliance.llm_reviewer import run_llm_review

        result = run_llm_review([])
        assert result == []

    def test_all_preamble_clauses(self):
        """全部为 PREAMBLE → 空结果。"""
        from contract_review.compliance.llm_reviewer import run_llm_review
        from contract_review.core.models import Clause, ClauseCategory

        clauses = [
            Clause(clause_id="PREAMBLE", level=0, title="", text="头部",
                   category=ClauseCategory.GENERAL, char_span=(0, 2)),
        ]
        result = run_llm_review(clauses)
        assert result == []


# ═══════════════════════════════════════════════════════════════════════════════
# 管线集成
# ═══════════════════════════════════════════════════════════════════════════════


class TestPipelineLLMIntegration:
    """管线集成——use_llm=False 时不应调用 LLM。"""

    def test_pipeline_without_llm(self, sample_docx_path):
        """use_llm=False 时 pipeline 正常运行，无 LLM 输出。"""
        from contract_review.orchestration import run_pipeline

        result = run_pipeline(str(sample_docx_path))
        assert result["llm_findings"] == []
        assert result["conflict_report"] is None

    def test_pipeline_returns_llm_keys(self, sample_docx_path):
        """pipeline 返回 dict 应包含 llm_findings 和 conflict_report key。"""
        from contract_review.orchestration import run_pipeline

        result = run_pipeline(str(sample_docx_path))
        assert "llm_findings" in result
        assert "conflict_report" in result
        assert result["report"].score >= 0
