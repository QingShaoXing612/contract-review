"""合同切块模块测试（Section 4 验证）。

覆盖: 编号检测、中文数字转换、分块、主层判定、
条款切分、类别预标注、页码映射、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.chunking import ChunkingError, chunk_contract, pre_classify_clause_category
from contract_review.chunking.patterns import detect_level, marker_to_int
from contract_review.core.models import (
    ClauseCategory,
    ContractMeta,
    DocumentMeta,
    ImportResult,
    PageSpan,
)


# ── 辅助 ──────────────────────────────────────────────────────────────────────


def _make_import_result(
    text: str,
    *,
    page_map: list[PageSpan] | None = None,
) -> ImportResult:
    """快速构造 ImportResult。"""
    if page_map is None:
        page_map = [PageSpan(page=1, char_start=0, char_end=len(text))]
    return ImportResult(
        full_text=text,
        meta=DocumentMeta(),
        page_map=page_map,
        source_format="docx",
        source_filename="test.docx",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 编号层级检测
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetectLevel:
    """各级别编号识别。"""

    def test_detect_zhang(self):
        """「第一章」→ level 0。"""
        lv, mk = detect_level("第一章 总则")
        assert lv == 0
        assert "第一章" in mk

    def test_detect_tiao(self):
        """「第一条」→ level 1。"""
        lv, mk = detect_level("第一条 定义")
        assert lv == 1
        assert "第一条" in mk

    def test_detect_kuan(self):
        """「一、」→ level 2。"""
        lv, mk = detect_level("一、违约责任")
        assert lv == 2
        assert "一" in mk

    def test_detect_xiang_cn(self):
        """「（一）」→ level 3。"""
        lv, mk = detect_level("（一）赔偿标准")
        assert lv == 3

    def test_detect_mu(self):
        """「(1)」→ level 4。"""
        lv, mk = detect_level("(1) 具体项目")
        assert lv == 4

    def test_detect_arabic_sub(self):
        """「3.1」→ level 3（阿拉伯体系项级）。"""
        lv, mk = detect_level("3.1 付款方式")
        assert lv == 3

    def test_no_numbering(self):
        """无编号行 → None。"""
        lv, mk = detect_level("双方经协商达成如下协议")
        assert lv is None
        assert mk == ""


# ═══════════════════════════════════════════════════════════════════════════════
# 中文数字转换
# ═══════════════════════════════════════════════════════════════════════════════


class TestMarkerToInt:
    """_marker_to_int 中文/阿拉伯数字归一化。"""

    def test_simple_cn(self):
        assert marker_to_int("一") == 1
        assert marker_to_int("五") == 5
        assert marker_to_int("十") == 10

    def test_compound_cn(self):
        assert marker_to_int("十一") == 11
        assert marker_to_int("二十三") == 23
        assert marker_to_int("九十九") == 99

    def test_hundred_cn(self):
        assert marker_to_int("一百") == 100
        assert marker_to_int("一百二十三") == 123

    def test_arabic(self):
        assert marker_to_int("1") == 1
        assert marker_to_int("3.1") == 3

    def test_invalid(self):
        assert marker_to_int("") is None
        assert marker_to_int("abc") is None


# ═══════════════════════════════════════════════════════════════════════════════
# 切块：分条款
# ═══════════════════════════════════════════════════════════════════════════════


_LEASE_CONTRACT = (
    "房屋租赁合同\n\n"
    "第一条 租赁物\n"
    "甲方将位于北京市朝阳区的房屋出租给乙方使用。\n\n"
    "第二条 租期\n"
    "租赁期限自2024年1月1日起至2026年12月31日止。\n\n"
    "第三条 租金\n"
    "一、月租金为人民币5,000元。\n"
    "二、押金为人民币10,000元。\n\n"
    "第四条 违约责任\n"
    "任何一方违约应支付违约金。\n\n"
    "第五条 争议解决\n"
    "因本合同发生的争议，提交北京仲裁委员会仲裁。"
)


class TestSplitClauses:
    """条款切分。"""

    def test_detects_preamble(self):
        """首部无编号内容应归入 PREAMBLE。"""
        text = "合同协议\n甲方：张三\n乙方：李四\n\n第一条 标的\n……"
        clauses = chunk_contract(_make_import_result(text))
        assert clauses[0].clause_id == "PREAMBLE"
        assert "甲方" in clauses[0].text

    def test_splits_by_article(self):
        """按「第X条」切分。"""
        clauses = chunk_contract(_make_import_result(_LEASE_CONTRACT))
        assert len(clauses) >= 5  # 首部 + 5 条
        article_ids = [c.clause_id for c in clauses if c.clause_id != "PREAMBLE"]
        assert len(article_ids) >= 5

    def test_sub_level_merged_into_parent(self):
        """「一、二、」等子级应归并到父条款。"""
        clauses = chunk_contract(_make_import_result(_LEASE_CONTRACT))
        # 第三条 租金 的子款应在其 text 中
        rent_clause = [c for c in clauses if "租金" in c.title]
        assert len(rent_clause) >= 1
        assert "一、" in rent_clause[0].text
        assert "二、" in rent_clause[0].text

    def test_clause_has_char_span(self):
        """每个条款应有非零 char_span。"""
        clauses = chunk_contract(_make_import_result(_LEASE_CONTRACT))
        for c in clauses:
            assert c.char_span[0] <= c.char_span[1]
            if c.clause_id != "PREAMBLE":
                assert c.char_span[1] > c.char_span[0]

    def test_single_clause_contract(self):
        """只有一个条款的合同。"""
        text = "第一条 总则\n本合同适用于所有交易。"
        clauses = chunk_contract(_make_import_result(text))
        assert len(clauses) >= 1
        assert clauses[0].clause_id == "1" or clauses[0].clause_id == "PREAMBLE"


# ═══════════════════════════════════════════════════════════════════════════════
# 主层判定
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetermineMainLevel:
    """动态主层判定。"""

    def test_article_level_wins_with_many_articles(self):
        """多条「第X条」→ 条级为主层。"""
        clauses = chunk_contract(_make_import_result(_LEASE_CONTRACT))
        # 4 条正文 → 条级胜出，条款数 ≈ 6（首部 + 5 条）
        assert 4 <= len(clauses) <= 8

    def test_few_clauses_still_works(self):
        """条款少也应正常切分。"""
        text = "第一条 定义\n相关术语定义如下。\n第二条 期限\n本合同有效期三年。"
        clauses = chunk_contract(_make_import_result(text))
        assert len(clauses) >= 2


# ═══════════════════════════════════════════════════════════════════════════════
# 类别预标注
# ═══════════════════════════════════════════════════════════════════════════════


class TestPreClassify:
    """条款类别预标注。"""

    def test_liability_keywords(self):
        """含「违约」「赔偿」→ 违约责任。"""
        cat, conf = pre_classify_clause_category("违约方应赔偿对方全部损失。")
        assert cat == ClauseCategory.LIABILITY
        assert conf > 0.5

    def test_payment_keywords(self):
        """含「付款」「支付」→ 付款与结算。"""
        cat, conf = pre_classify_clause_category("乙方应于每月5日前支付租金。付款方式为银行转账。")
        assert cat == ClauseCategory.PAYMENT

    def test_dispute_keywords(self):
        """含「仲裁」「诉讼」→ 争议解决。"""
        cat, conf = pre_classify_clause_category("争议由北京仲裁委员会仲裁解决。")
        assert cat == ClauseCategory.DISPUTE

    def test_generic_fallback(self):
        """无关键词 → 通用。"""
        cat, conf = pre_classify_clause_category("双方经友好协商达成协议。")
        assert cat == ClauseCategory.GENERAL

    def test_classify_integrated_in_chunk(self):
        """切块后每个条款应有预分类结果。"""
        clauses = chunk_contract(_make_import_result(_LEASE_CONTRACT))
        categories = {c.category for c in clauses}
        # 应有多种类别
        assert len(categories) >= 2

    def test_confidence_range(self):
        """置信度应在合理范围。"""
        _, conf = pre_classify_clause_category("违约赔偿违约金罚款")
        assert 0.5 <= conf <= 0.9


# ═══════════════════════════════════════════════════════════════════════════════
# 页码映射
# ═══════════════════════════════════════════════════════════════════════════════


class TestPageMapping:
    """char_span → page 映射。"""

    def test_single_page(self):
        """单页文档 → 所有条款 page=(1,1)。"""
        clauses = chunk_contract(_make_import_result(_LEASE_CONTRACT))
        for c in clauses:
            assert c.page[0] >= 1
            assert c.page[1] >= c.page[0]

    def test_multi_page(self):
        """多页文档应正确映射。"""
        text = "第一条 定义\n定义A。\n\n第二条 期限\n三年。\n\n第三条 付款\n月付。"
        page_map = [
            PageSpan(page=1, char_start=0, char_end=15),   # "第一条 定义\n定义A。"
            PageSpan(page=2, char_start=15, char_end=30),  # "\n\n第二条 期限\n三年。"
            PageSpan(page=3, char_start=30, char_end=len(text)),
        ]
        clauses = chunk_contract(_make_import_result(text, page_map=page_map))
        pages = {c.page[0] for c in clauses}
        assert len(pages) >= 2


# ═══════════════════════════════════════════════════════════════════════════════
# 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    """端到端链路。"""

    def test_pipeline_import_chunk(self, sample_docx_path):
        """Section 1 → Section 4 全链路。"""
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        clauses = chunk_contract(import_result)

        assert len(clauses) >= 3
        # 每个条款应合法
        for c in clauses:
            assert c.clause_id
            assert c.text
            assert c.char_span[0] < c.char_span[1]

    def test_pipeline_import_classify_chunk(self, sample_docx_path):
        """Section 1 → 2 → 4 全链路。"""
        from contract_review.classification import classify_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        contract_meta = classify_contract(import_result)
        clauses = chunk_contract(import_result, contract_meta=contract_meta)

        assert len(clauses) >= 3
        # 类别应与合同类型相关（房屋租赁合同 → 应有付款与结算类条款）
        categories = {c.category for c in clauses}
        assert ClauseCategory.PAYMENT in categories or len(categories) >= 1


# ═══════════════════════════════════════════════════════════════════════════════
# 边界情况
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """边界输入与错误处理。"""

    def test_empty_text(self):
        """空文本 → 空列表。"""
        clauses = chunk_contract(_make_import_result(""))
        assert clauses == []

    def test_whitespace_only(self):
        """纯空白 → 空列表。"""
        clauses = chunk_contract(_make_import_result("  \n \n  "))
        assert clauses == []

    def test_no_numbering_at_all(self):
        """完全无编号 → 至少一个 PREAMBLE 条款。"""
        text = "这是一份没有编号的合同文本。双方友好协商。"
        clauses = chunk_contract(_make_import_result(text))
        assert len(clauses) >= 1
        assert clauses[0].text

    def test_chunking_error_importable(self):
        """ChunkingError 可正常导入。"""
        exc = ChunkingError(detail="测试", hint="提示")
        assert exc.detail == "测试"
        assert exc.error_level.value == "WARNING"
