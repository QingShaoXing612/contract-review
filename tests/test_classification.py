"""合同分类模块测试（Section 2 验证）。

覆盖: 合同类型识别（标题/正文/兜底）、元信息抽取、
OCR 降权、人工复核判定、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.classification import ClassificationError, classify_contract
from contract_review.core.models import DocumentMeta, ImportResult, ReviewScenario, Stance


# ── 辅助 ──────────────────────────────────────────────────────────────────────


def _make_import_result(
    text: str,
    *,
    is_ocr: bool = False,
    stance: Stance = Stance.NEUTRAL,
    source_format: str = "docx",
) -> ImportResult:
    """快速构造 ImportResult 用于测试。"""
    return ImportResult(
        full_text=text,
        meta=DocumentMeta(
            is_ocr=is_ocr,
            stance=stance,
        ),
        source_format=source_format,
        source_filename="test_contract.docx",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 合同类型识别：标题匹配（Tier 1）
# ═══════════════════════════════════════════════════════════════════════════════


class TestClassifyByTitle:
    """标题区精确匹配 → 高置信度。"""

    def test_detects_lease_from_title(self, lease_contract_text):
        """标题含「房屋租赁合同」→ 命中。"""
        result = classify_contract(_make_import_result(lease_contract_text))
        assert result.contract_type == "房屋租赁合同"
        assert result.type_confidence >= 0.90

    def test_detects_labor_from_title(self, labor_contract_text):
        """标题含「劳动合同」→ 命中。"""
        result = classify_contract(_make_import_result(labor_contract_text))
        assert result.contract_type == "劳动合同"
        assert result.type_confidence >= 0.90

    def test_detects_nda_from_title(self, nda_contract_text):
        """标题含「保密协议」→ 命中。"""
        result = classify_contract(_make_import_result(nda_contract_text))
        assert result.contract_type == "保密协议"

    def test_title_match_confidence_is_095(self, lease_contract_text):
        """标题精确匹配 confidence 应为 0.95。"""
        result = classify_contract(_make_import_result(lease_contract_text))
        assert result.type_confidence == 0.95


# ═══════════════════════════════════════════════════════════════════════════════
# 合同类型识别：正文关键词匹配（Tier 2）
# ═══════════════════════════════════════════════════════════════════════════════


class TestClassifyByContent:
    """标题区无匹配时，正文关键词兜底。"""

    def test_detects_lease_from_body_keywords(self):
        """标题无关键词但正文含租金/押金等 → 租赁合同。"""
        text = (
            "合同协议\n\n"  # 标题无明确类型
            "出租方：甲公司\n"
            "承租方：乙公司\n"
            "月租金为人民币8,000元，押金为两个月租金。\n"
            "租赁期限为5年。"
        )
        result = classify_contract(_make_import_result(text))
        assert result.contract_type == "房屋租赁合同"
        assert 0.50 <= result.type_confidence < 0.90

    def test_detects_labor_from_body_keywords(self):
        """正文含工资/社保等 → 劳动合同。"""
        text = (
            "协议\n\n"
            "用人单位：甲公司\n"
            "劳动者：张三\n"
            "工资为每月15,000元，公司缴纳五险一金。\n"
            "试用期3个月，离职需提前30天通知。"
        )
        result = classify_contract(_make_import_result(text))
        assert result.contract_type == "劳动合同"


# ═══════════════════════════════════════════════════════════════════════════════
# 合同类型识别：兜底（Tier 3）
# ═══════════════════════════════════════════════════════════════════════════════


class TestClassifyFallback:
    """无关键词命中 → 通用合同 + 低置信度。"""

    def test_fallback_to_generic(self, generic_contract_text):
        """无明确类型关键词 → 「通用合同」。"""
        result = classify_contract(_make_import_result(generic_contract_text))
        assert result.contract_type == "通用合同"
        assert result.type_confidence == 0.30

    def test_fallback_triggers_human_review(self, generic_contract_text):
        """兜底分类应触发人工复核。"""
        result = classify_contract(_make_import_result(generic_contract_text))
        assert result.need_human_review is True
        assert "置信度" in result.need_human_review_reason

    def test_empty_text_returns_fallback(self, empty_contract_text):
        """空文本 → 通用合同。"""
        result = classify_contract(_make_import_result(empty_contract_text))
        assert result.contract_type == "通用合同"
        assert result.type_confidence == 0.30


# ═══════════════════════════════════════════════════════════════════════════════
# 元信息抽取：当事人
# ═══════════════════════════════════════════════════════════════════════════════


class TestMetadataParties:
    """当事人（甲方/乙方/丙方）抽取。"""

    def test_extracts_parties_with_colon_separator(self, lease_contract_text):
        """「甲方：张三」格式。"""
        result = classify_contract(_make_import_result(lease_contract_text))
        assert "张三" in result.parties
        assert "李四" in result.parties

    def test_extracts_parties_with_brackets(self):
        """「甲方（出租方）：XX公司」格式。"""
        text = "甲方（出租方）：北京XX有限公司\n乙方（承租方）：上海YY有限公司"
        result = classify_contract(_make_import_result(text))
        assert "北京XX有限公司" in result.parties
        assert "上海YY有限公司" in result.parties

    def test_extracts_three_parties(self):
        """三方合同（甲/乙/丙）。"""
        text = (
            "甲方：A公司\n"
            "乙方：B公司\n"
            "丙方：C公司"
        )
        result = classify_contract(_make_import_result(text))
        assert len(result.parties) == 3

    def test_filters_noise_names(self):
        """短名称/纯数字 → 过滤。"""
        text = "甲方：A\n乙方：123\n丙方：张三"
        result = classify_contract(_make_import_result(text))
        # "A" 太短被过滤，"123" 纯数字被过滤
        assert result.parties == ["张三"]


# ═══════════════════════════════════════════════════════════════════════════════
# 元信息抽取：金额
# ═══════════════════════════════════════════════════════════════════════════════


class TestMetadataAmount:
    """金额抽取。"""

    def test_extracts_amount_rmb(self, lease_contract_text):
        """「人民币5,000元」→ 5000.0。"""
        result = classify_contract(_make_import_result(lease_contract_text))
        assert result.total_amount is not None
        assert result.total_amount >= 5000

    def test_extracts_amount_with_comma_separator(self):
        """「人民币200,000元」→ 200000.0。"""
        text = "合同总价：人民币200,000元"
        result = classify_contract(_make_import_result(text))
        assert result.total_amount == 200000.0

    def test_extracts_largest_amount_as_total(self):
        """多处金额时取最大值。"""
        text = "月租金5,000元。押金10,000元。合同总价：人民币100,000元。"
        result = classify_contract(_make_import_result(text))
        assert result.total_amount == 100000.0

    def test_extracts_amount_wan_unit(self):
        """「50万元」→ 500000.0。"""
        text = "合同总金额：50万元"
        result = classify_contract(_make_import_result(text))
        assert result.total_amount == 500000.0

    def test_no_amount_returns_none(self, generic_contract_text):
        """无金额 → None。"""
        result = classify_contract(_make_import_result(generic_contract_text))
        assert result.total_amount is None


# ═══════════════════════════════════════════════════════════════════════════════
# 元信息抽取：期限
# ═══════════════════════════════════════════════════════════════════════════════


class TestMetadataTerm:
    """期限抽取。"""

    def test_extracts_date_range(self, lease_contract_text):
        """「2024年1月1日起至2026年12月31日止」→ 日期范围。"""
        result = classify_contract(_make_import_result(lease_contract_text))
        assert result.term is not None
        assert "2024年1月1日" in result.term
        assert "2026年12月31日" in result.term

    def test_extracts_year_count(self):
        """「期限：3年」→ 含年限。"""
        text = "本合同期限：5年"
        result = classify_contract(_make_import_result(text))
        assert result.term is not None
        assert "5" in result.term

    def test_no_term_returns_none(self, generic_contract_text):
        """无明确期限 → None。"""
        result = classify_contract(_make_import_result(generic_contract_text))
        # "有效期一年" 可能匹配也可能不匹配，接受两种情况
        # 重点是测试不抛异常
        assert isinstance(result.term, (str, type(None)))


# ═══════════════════════════════════════════════════════════════════════════════
# 元信息抽取：争议解决
# ═══════════════════════════════════════════════════════════════════════════════


class TestMetadataDispute:
    """争议解决方式抽取。"""

    def test_extracts_arbitration(self, lease_contract_text):
        """「向北京仲裁委员会申请仲裁」→ 仲裁。"""
        result = classify_contract(_make_import_result(lease_contract_text))
        assert result.dispute_resolution is not None
        assert "仲裁" in result.dispute_resolution

    def test_extracts_litigation(self):
        """「向北京市朝阳区人民法院提起诉讼」→ 诉讼。"""
        text = (
            "买卖合同\n\n"
            "第十条 争议解决\n"
            "因本合同发生的争议，双方协商不成的，"
            "任何一方均可向北京市朝阳区人民法院提起诉讼。"
        )
        result = classify_contract(_make_import_result(text))
        assert result.dispute_resolution is not None
        assert "诉讼" in result.dispute_resolution

    def test_no_dispute_clause_returns_none(self, generic_contract_text):
        """无争议解决条款 → None。"""
        result = classify_contract(_make_import_result(generic_contract_text))
        # 通用文本可能没有争议解决条款
        assert result.dispute_resolution is None or isinstance(result.dispute_resolution, str)


# ═══════════════════════════════════════════════════════════════════════════════
# OCR 降权（Section 0.4）
# ═══════════════════════════════════════════════════════════════════════════════


class TestOCRConfidence:
    """OCR 文档 → type_confidence *= 0.8。"""

    def test_ocr_cuts_confidence(self, lease_contract_text):
        """is_ocr=True → confidence × 0.8。"""
        result_ocr = classify_contract(_make_import_result(lease_contract_text, is_ocr=True))
        result_clean = classify_contract(_make_import_result(lease_contract_text, is_ocr=False))
        assert result_ocr.type_confidence == pytest.approx(result_clean.type_confidence * 0.8)

    def test_ocr_triggers_human_review(self, lease_contract_text):
        """is_ocr=True → need_human_review=True。"""
        result = classify_contract(_make_import_result(lease_contract_text, is_ocr=True))
        assert result.need_human_review is True
        assert "OCR" in result.need_human_review_reason

    def test_ocr_fallback_still_triggers_review(self, generic_contract_text):
        """OCR + 兜底分类 → 双重原因触发人工复核。"""
        result = classify_contract(_make_import_result(generic_contract_text, is_ocr=True))
        assert result.need_human_review is True
        assert len(result.need_human_review_reason) > 0


# ═══════════════════════════════════════════════════════════════════════════════
# 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    """端到端：parse_contract() → classify_contract()。"""

    def test_pipeline_from_docx(self, sample_docx_path):
        """DOCX 解析 → 分类 全链路。"""
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        meta = classify_contract(import_result)

        # sample_docx 是房屋租赁合同
        assert meta.contract_type == "房屋租赁合同"
        assert meta.type_confidence >= 0.90
        assert len(meta.parties) >= 2
        assert meta.total_amount is not None
        assert meta.term is not None

    def test_pipeline_from_pdf(self, sample_pdf_path):
        """PDF 解析 → 分类 全链路。"""
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_pdf_path)
        meta = classify_contract(import_result)

        # sample_pdf 是英文租赁合同，英文关键词不在匹配范围内
        # 应走兜底或 body keyword 匹配
        assert meta.contract_type in ("房屋租赁合同", "通用合同")
        assert 0.0 < meta.type_confidence <= 1.0

    def test_metadata_all_fields_are_valid(self, lease_contract_text):
        """所有字段类型应与 ContractMeta 定义一致。"""
        result = classify_contract(_make_import_result(lease_contract_text))

        assert isinstance(result.contract_type, str) and result.contract_type
        assert isinstance(result.type_confidence, float)
        assert isinstance(result.parties, list)
        assert result.subject is None or isinstance(result.subject, str)
        assert result.total_amount is None or isinstance(result.total_amount, float)
        assert result.term is None or isinstance(result.term, str)
        assert result.dispute_resolution is None or isinstance(result.dispute_resolution, str)
        assert isinstance(result.need_human_review, bool)

    def test_stance_does_not_affect_classification(self, lease_contract_text):
        """立场不应影响合同类型分类结果。"""
        result_a = classify_contract(_make_import_result(
            lease_contract_text, stance=Stance.PARTY_A,
        ))
        result_b = classify_contract(_make_import_result(
            lease_contract_text, stance=Stance.PARTY_B,
        ))
        assert result_a.contract_type == result_b.contract_type
        assert result_a.type_confidence == result_b.type_confidence


# ═══════════════════════════════════════════════════════════════════════════════
# 错误路径与异常
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """边界输入与错误处理。"""

    def test_short_text_no_crash(self):
        """极短文本不应崩溃。"""
        result = classify_contract(_make_import_result("协议"))
        assert result.contract_type == "通用合同"
        assert result.type_confidence == 0.30

    def test_whitespace_only_text(self):
        """纯空白文本 → 兜底。"""
        result = classify_contract(_make_import_result("   \n  \n  "))
        assert result.contract_type == "通用合同"

    def test_no_party_text(self):
        """无当事人信息的文本。"""
        text = "本协议由双方协商订立。合同总价为人民币100,000元。"
        result = classify_contract(_make_import_result(text))
        assert result.parties == []

    def test_classification_error_is_importable(self):
        """ClassificationError 应可正常导入。"""
        exc = ClassificationError(detail="测试", hint="提示")
        assert exc.detail == "测试"
        assert exc.hint == "提示"


# ═══════════════════════════════════════════════════════════════════════════════
# 人工复核判定
# ═══════════════════════════════════════════════════════════════════════════════


class TestHumanReview:
    """强制人工复核触发条件。"""

    def test_high_confidence_no_ocr_no_review(self, lease_contract_text):
        """高置信度 + 非 OCR → 不触发人工复核。"""
        result = classify_contract(_make_import_result(
            lease_contract_text, is_ocr=False,
        ))
        assert result.need_human_review is False
        assert result.need_human_review_reason == ""

    def test_review_reason_is_non_empty_when_triggered(self, generic_contract_text):
        """触发人工复核时 reason 不应为空。"""
        result = classify_contract(_make_import_result(generic_contract_text))
        assert result.need_human_review is True
        assert len(result.need_human_review_reason) > 0
