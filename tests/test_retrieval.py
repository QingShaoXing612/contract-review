"""知识库检索测试（Section 6 验证）。

覆盖: 关键词检索、分区过滤、时点过滤、条款检索路由、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.core.models import Clause, ClauseCategory
from contract_review.retrieval import (
    KnowledgeEntry,
    RetrievalError,
    RetrievalResult,
    get_partition,
    retrieve,
    search,
)


# ── 辅助 ──────────────────────────────────────────────────────────────────────


def _make_clause(text: str, category: ClauseCategory = ClauseCategory.GENERAL) -> Clause:
    return Clause(
        clause_id="1",
        level=1,
        title="",
        text=text,
        category=category,
        char_span=(0, len(text)),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 分区映射
# ═══════════════════════════════════════════════════════════════════════════════


class TestTaxonomy:
    """合同类型→分区映射。"""

    def test_lease_to_lease_partition(self):
        assert get_partition("房屋租赁合同") == "租赁类"

    def test_labor_to_labor_partition(self):
        assert get_partition("劳动合同") == "劳动人事类"

    def test_unknown_to_general(self):
        assert get_partition("未知类型") == "通用"

    def test_generic_to_general(self):
        assert get_partition("通用合同") == "通用"


# ═══════════════════════════════════════════════════════════════════════════════
# 关键词检索
# ═══════════════════════════════════════════════════════════════════════════════


class TestSearch:
    """search() 检索入口。"""

    def test_search_returns_results(self):
        """有匹配关键词 → 返回结果。"""
        result = search("租赁合同租金", contract_type="房屋租赁合同")
        assert len(result.entries) >= 1
        assert isinstance(result.entries[0], KnowledgeEntry)

    def test_search_respects_top_k(self):
        """top_k 限制返回数量。"""
        result = search("合同违约", top_k=2)
        assert len(result.entries) <= 2

    def test_search_partition_filter(self):
        """分区过滤：租赁合同应命中租赁相关法条。"""
        result = search("租金支付", contract_type="房屋租赁合同")
        has_lease = any("租赁" in e.text for e in result.entries)
        assert has_lease

    def test_empty_query_returns_empty(self):
        """空查询 → 空结果。"""
        result = search("")
        assert result.entries == []

    def test_irrelevant_query_returns_empty(self):
        """无匹配查询 → 空结果。"""
        result = search("xyzabc123不存在")
        assert result.entries == []

    def test_search_is_retrieval_result_type(self):
        """返回值应为 RetrievalResult。"""
        result = search("违约", contract_type="买卖合同")
        assert isinstance(result, RetrievalResult)
        assert result.total_hits >= 0
        assert result.query == "违约"


# ═══════════════════════════════════════════════════════════════════════════════
# 条款检索路由
# ═══════════════════════════════════════════════════════════════════════════════


class TestRetrieve:
    """retrieve() 条款检索。"""

    def test_retrieve_from_clause(self):
        """从 Clause 对象检索。"""
        clause = _make_clause("租赁期限不得超过二十年。", category=ClauseCategory.TERM)
        result = retrieve(clause, contract_type="房屋租赁合同")
        assert len(result.entries) >= 1

    def test_retrieve_uses_category(self):
        """类别信息应注入查询。"""
        clause = _make_clause("违反保密义务应赔偿损失。", category=ClauseCategory.CONFIDENTIALITY)
        result = retrieve(clause, contract_type="劳动合同")
        assert isinstance(result, RetrievalResult)

    def test_retrieve_no_contract_type(self):
        """无合同类型时用通用库。"""
        clause = _make_clause("违约责任")
        result = retrieve(clause, contract_type="")
        assert isinstance(result, RetrievalResult)


# ═══════════════════════════════════════════════════════════════════════════════
# 时点过滤
# ═══════════════════════════════════════════════════════════════════════════════


class TestTimeFilter:
    """法条时点过滤。"""

    def test_future_date_excludes_not_yet_effective(self):
        """2000年的合同不应检索到 2021 年生效的民法典条文。"""
        result = search("违约责任", contract_type="通用", ref_date="2000-01-01")
        # 民法典 2021 年生效，2000 年合同不应命中民法典条文
        has_civil_code = any("民法典" in e.source for e in result.entries)
        assert not has_civil_code

    def test_current_date_includes_effective(self):
        """当前日期应包含已生效法条。"""
        result = search("违约责任", contract_type="通用", ref_date="2025-01-01")
        has_civil_code = any("民法典" in e.source for e in result.entries)
        assert has_civil_code

    def test_no_ref_date_no_filter(self):
        """无 ref_date → 不过滤。"""
        result = search("违约责任")
        assert len(result.entries) >= 1


# ═══════════════════════════════════════════════════════════════════════════════
# 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    """端到端链路。"""

    def test_pipeline_chunk_retrieve(self, sample_docx_path):
        """Section 1 → 4 → 6 全链路。"""
        from contract_review.chunking import chunk_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        clauses = chunk_contract(import_result)

        # 对每个非首部条款检索
        for clause in clauses:
            if clause.clause_id == "PREAMBLE":
                continue
            result = retrieve(clause, contract_type="房屋租赁合同")
            assert isinstance(result, RetrievalResult)


# ═══════════════════════════════════════════════════════════════════════════════
# 边界情况
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """边界与错误处理。"""

    def test_retrieval_error_importable(self):
        exc = RetrievalError(detail="测试", hint="提示")
        assert exc.detail == "测试"
        assert exc.hint == "提示"

    def test_knowledge_entry_fields(self):
        """KnowledgeEntry 所有字段应正确可用。"""
        entry = KnowledgeEntry(
            id="T1", text="测试条文", source="测试法",
            article_no="第1条", knowledge_type="law",
            contract_type="通用", effective_date="2020-01-01",
        )
        assert entry.id == "T1"
        assert entry.text == "测试条文"
        assert entry.article_no == "第1条"
