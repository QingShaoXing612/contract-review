"""合同导入模块测试（Section 1 验证）。

覆盖: DOCX / PDF / 图片解析、错误路径、元数据、offset 一致性。
"""

from __future__ import annotations

import pytest

from contract_review.core.models import ErrorLevel, ReviewScenario, Stance
from contract_review.importing import (
    EncryptedPDFError,
    OCRFailureError,
    ParseError,
    UnsupportedFormatError,
    parse_contract,
)
from contract_review.importing.docx_parser import parse_docx
from contract_review.importing.parser import SUPPORTED_EXTENSIONS

# Tesseract OCR 是可选系统依赖——未安装时跳过图片 OCR 测试
try:
    import pytesseract

    # 仅 import 成功不够，还需验证 Tesseract 二进制可用
    try:
        pytesseract.get_tesseract_version()
        TESSERACT_AVAILABLE = True
    except pytesseract.TesseractNotFoundError:
        TESSERACT_AVAILABLE = False
except ImportError:
    TESSERACT_AVAILABLE = False


# ═══════════════════════════════════════════════════════════════════════════════
# DOCX 解析
# ═══════════════════════════════════════════════════════════════════════════════


class TestParseDocx:
    """parse_docx() 单元测试。"""

    def test_extracts_full_text(self, sample_docx_path):
        """应提取完整的中文合同文本。"""
        full_text, page_map, is_ocr = parse_docx(sample_docx_path)

        assert len(full_text) > 100
        assert is_ocr is False
        assert "房屋租赁合同" in full_text
        assert "甲方" in full_text
        assert "乙方" in full_text
        assert "第一条 租赁物" in full_text
        assert "第八条 违约责任" in full_text

    def test_page_map_not_empty(self, sample_docx_path):
        """页码映射不应为空。"""
        _, page_map, _ = parse_docx(sample_docx_path)

        assert len(page_map) >= 1
        assert all(p.page >= 1 for p in page_map)
        assert all(p.char_start <= p.char_end for p in page_map)

    def test_page_map_covers_full_text(self, sample_docx_path):
        """页码映射的最后一个 char_end 应等于全文长度。"""
        full_text, page_map, _ = parse_docx(sample_docx_path)

        assert page_map[-1].char_end == len(full_text)

    def test_table_rendered_as_markdown(self, sample_docx_path):
        """表格应转换为 Markdown 表格格式。"""
        full_text, _, _ = parse_docx(sample_docx_path)

        assert "|" in full_text
        assert "项目" in full_text
        assert "月租金" in full_text
        assert "押金" in full_text

    def test_multi_page_from_page_breaks(self, sample_docx_path):
        """显式分页符应触发多页拆分。"""
        _, page_map, _ = parse_docx(sample_docx_path)

        # sample_docx 包含一个分页符 → 至少 2 页
        assert len(page_map) >= 2, f"Expected >= 2 pages, got {len(page_map)}"

    def test_empty_document(self, empty_docx_path):
        """空白文档不应抛异常，返回空文本。"""
        full_text, page_map, is_ocr = parse_docx(empty_docx_path)

        assert is_ocr is False
        assert isinstance(full_text, str)
        assert len(page_map) >= 1

    def test_invalid_file_raises(self, tmp_path):
        """非 DOCX 文件应抛出 UnsupportedFormatError。"""
        fake = tmp_path / "not_a_docx.docx"
        fake.write_text("this is text, not a docx")

        with pytest.raises(UnsupportedFormatError):
            parse_docx(fake)


class TestParseDocxOffsets:
    """offset 一致性验证 —— 这是全管线定位的生命线。"""

    def test_page_spans_non_overlapping(self, sample_docx_path):
        """页面 span 之间不应重叠。"""
        _, page_map, _ = parse_docx(sample_docx_path)

        for i in range(len(page_map) - 1):
            assert page_map[i].char_end <= page_map[i + 1].char_start, (
                f"Page {page_map[i].page} end={page_map[i].char_end} "
                f"overlaps page {page_map[i+1].page} start={page_map[i+1].char_start}"
            )

    def test_page_text_can_be_sliced(self, sample_docx_path):
        """用 char_span 切片 full_text 应能复现各页内容。"""
        full_text, page_map, _ = parse_docx(sample_docx_path)

        for p in page_map:
            sliced = full_text[p.char_start:p.char_end]
            assert len(sliced) > 0, f"Page {p.page} has empty slice"


# ═══════════════════════════════════════════════════════════════════════════════
# PDF 解析
# ═══════════════════════════════════════════════════════════════════════════════


class TestParsePdf:
    """parse_pdf() 单元测试。"""

    def test_extracts_text_from_text_pdf(self, sample_pdf_path):
        """应从含提取文本的 PDF 中获取内容。"""
        from contract_review.importing.pdf_parser import parse_pdf

        full_text, page_map, is_ocr = parse_pdf(sample_pdf_path)

        assert len(full_text) > 50
        assert is_ocr is False  # 文本 PDF，不触发 OCR
        assert "LEASE AGREEMENT" in full_text
        assert "Article 1" in full_text
        assert "Article 3" in full_text

class TestParsePdfDirect:
    """直接调用 pdf_parser.parse_pdf（绕过 dispatch 层）。"""

    def test_multi_page_pdf(self, sample_pdf_path):
        """多页 PDF 应返回对应页数的 page_map。"""
        from contract_review.importing.pdf_parser import parse_pdf

        full_text, page_map, is_ocr = parse_pdf(sample_pdf_path)

        # sample_pdf 有 2 页
        assert len(page_map) == 2, f"Expected 2 pages, got {len(page_map)}"
        assert page_map[0].page == 1
        assert page_map[1].page == 2

    def test_offsets_span_whole_text(self, sample_pdf_path):
        """页面 offset 应完整覆盖 full_text。"""
        from contract_review.importing.pdf_parser import parse_pdf

        full_text, page_map, _ = parse_pdf(sample_pdf_path)

        assert page_map[0].char_start == 0
        assert page_map[-1].char_end == len(full_text)

    def test_encrypted_pdf_raises(self, encrypted_pdf_path):
        """加密 PDF 应抛出 EncryptedPDFError (BLOCKING)。"""
        from contract_review.importing.pdf_parser import parse_pdf

        with pytest.raises(EncryptedPDFError) as exc_info:
            parse_pdf(encrypted_pdf_path)

        assert exc_info.value.error_level == ErrorLevel.BLOCKING
        err_text = str(exc_info.value).lower()
        assert any(kw in err_text for kw in ("加密", "password", "encrypted"))


# ═══════════════════════════════════════════════════════════════════════════════
# 图片 OCR
# ═══════════════════════════════════════════════════════════════════════════════


class TestParseImage:
    """图片格式解析测试。"""

    @pytest.mark.skipif(not TESSERACT_AVAILABLE, reason="Tesseract OCR 未安装")
    def test_image_sets_ocr_flag(self, sample_image_path):
        """图片导入 is_ocr 应为 True。"""
        result = parse_contract(sample_image_path)

        assert result.meta.is_ocr is True
        assert result.source_format == "image"

    @pytest.mark.skipif(not TESSERACT_AVAILABLE, reason="Tesseract OCR 未安装")
    def test_image_returns_single_page(self, sample_image_path):
        """单张图片应映射为 1 页。"""
        result = parse_contract(sample_image_path)

        assert len(result.page_map) == 1
        assert result.page_map[0].page == 1
        assert result.page_map[0].char_start == 0
        assert result.page_map[0].char_end == len(result.full_text)

    def test_image_without_tesseract_raises_ocr_error(self, sample_image_path):
        """无 Tesseract 时图片导入应抛出 OCRFailureError。"""
        if TESSERACT_AVAILABLE:
            pytest.skip("Tesseract 已安装，跳过此测试")

        with pytest.raises(OCRFailureError) as exc_info:
            parse_contract(sample_image_path)

        assert exc_info.value.error_level == ErrorLevel.BLOCKING


# ═══════════════════════════════════════════════════════════════════════════════
# parse_contract 主入口
# ═══════════════════════════════════════════════════════════════════════════════


class TestParseContractEntry:
    """parse_contract() 入口函数测试。"""

    def test_metadata_filled_for_docx(self, sample_docx_path):
        """应对 DOCX 正确填充所有元数据字段。"""
        result = parse_contract(
            sample_docx_path,
            stance=Stance.PARTY_B,
            sign_date="2024-03-15",
            perform_place="上海",
            review_scenario=ReviewScenario.EXISTING,
        )

        assert result.meta.stance == Stance.PARTY_B
        assert result.meta.sign_date == "2024-03-15"
        assert result.meta.perform_place == "上海"
        assert result.meta.review_scenario == ReviewScenario.EXISTING
        assert result.meta.is_ocr is False
        assert result.source_format == "docx"
        assert result.source_filename == sample_docx_path.name

    def test_metadata_filled_for_pdf(self, sample_pdf_path):
        """应对 PDF 正确填充元数据。"""
        result = parse_contract(
            sample_pdf_path,
            stance="甲方",
            sign_date="2025-01-01",
            perform_place="北京",
            review_scenario="待签新合同",
        )

        assert result.meta.stance == Stance.PARTY_A
        assert result.meta.sign_date == "2025-01-01"
        assert result.meta.perform_place == "北京"
        assert result.meta.review_scenario == ReviewScenario.NEW
        assert result.source_format == "pdf"

    def test_stance_default_handling(self, sample_docx_path):
        """未指定立场时应默认为中立。"""
        result = parse_contract(sample_docx_path)
        assert result.meta.stance == Stance.NEUTRAL

    def test_review_scenario_default_handling(self, sample_docx_path):
        """未指定审查场景时应默认为待签新合同。"""
        result = parse_contract(sample_docx_path)
        assert result.meta.review_scenario == ReviewScenario.NEW

    def test_full_text_is_non_empty(self, sample_docx_path):
        """导入结果中 full_text 不应为空。"""
        result = parse_contract(sample_docx_path)
        assert len(result.full_text) > 0

    def test_page_map_consistency_with_full_text(self, sample_docx_path):
        """page_map 的 span 应与 full_text 一致。"""
        result = parse_contract(sample_docx_path)

        for p in result.page_map:
            assert p.char_end <= len(result.full_text), (
                f"Page {p.page}: char_end={p.char_end} > full_text len={len(result.full_text)}"
            )
            sliced = result.full_text[p.char_start:p.char_end]
            assert len(sliced) > 0 or (
                p.char_start == p.char_end and p.char_start == 0
            ), f"Page {p.page} slice is unexpectedly empty"


# ═══════════════════════════════════════════════════════════════════════════════
# 错误路径
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """错误处理测试（Section 13.2）。"""

    def test_unsupported_format_txt(self):
        """.txt 文件应抛出 UnsupportedFormatError。"""
        with pytest.raises(UnsupportedFormatError) as exc_info:
            parse_contract("/tmp/test.txt")

        assert exc_info.value.error_level == ErrorLevel.BLOCKING
        assert exc_info.value.hint  # 应有排查建议

    def test_unsupported_format_unknown_ext(self):
        """未知扩展名应抛出 UnsupportedFormatError。"""
        with pytest.raises(UnsupportedFormatError):
            parse_contract("/tmp/contract.xyz")

    def test_file_not_found_valid_extension(self):
        """存在的扩展名但文件不存在 → FileNotFoundError。"""
        with pytest.raises(FileNotFoundError):
            parse_contract("/tmp/nonexistent_contract.pdf")

    def test_encrypted_pdf_via_entry(self, encrypted_pdf_path):
        """加密 PDF 通过 parse_contract 入口应抛出 EncryptedPDFError。"""
        with pytest.raises(EncryptedPDFError) as exc_info:
            parse_contract(encrypted_pdf_path)

        assert exc_info.value.error_level == ErrorLevel.BLOCKING

    def test_all_exceptions_are_parse_errors(self):
        """所有导入异常应为 ParseError 子类。"""
        assert issubclass(EncryptedPDFError, ParseError)
        assert issubclass(OCRFailureError, ParseError)
        assert issubclass(UnsupportedFormatError, ParseError)


# ═══════════════════════════════════════════════════════════════════════════════
# 异常属性
# ═══════════════════════════════════════════════════════════════════════════════


class TestExceptionAttributes:
    """每个异常都应携带 error_level、detail、hint。"""

    def test_encrypted_pdf_error_attributes(self):
        exc = EncryptedPDFError("/path/to/file.pdf")
        assert exc.error_level == ErrorLevel.BLOCKING
        assert exc.detail
        assert exc.hint

    def test_ocr_failure_error_attributes(self):
        exc = OCRFailureError("/path/to/scan.pdf")
        assert exc.error_level == ErrorLevel.BLOCKING
        assert exc.detail
        assert exc.hint

    def test_unsupported_format_error_attributes(self):
        exc = UnsupportedFormatError(".txt")
        assert exc.error_level == ErrorLevel.BLOCKING
        assert exc.detail
        assert exc.hint

    def test_parse_error_as_exception(self):
        """ParseError 应可被当作标准异常捕获。"""
        exc = ParseError(
            error_level=ErrorLevel.WARNING,
            detail="测试错误",
            hint="这是一条提示",
        )
        assert str(exc) == "测试错误"
        assert exc.error_level == ErrorLevel.WARNING


# ═══════════════════════════════════════════════════════════════════════════════
# 模块配置
# ═══════════════════════════════════════════════════════════════════════════════


class TestModuleConfig:
    """模块级常量/配置验证。"""

    def test_supported_extensions_includes_common_formats(self):
        """SUPPORTED_EXTENSIONS 应包含常见合同格式。"""
        assert ".pdf" in SUPPORTED_EXTENSIONS
        assert ".docx" in SUPPORTED_EXTENSIONS
        assert ".png" in SUPPORTED_EXTENSIONS
        assert ".jpg" in SUPPORTED_EXTENSIONS

    def test_supported_extensions_excludes_non_contract_formats(self):
        """不应将 .txt .html 等纳入支持列表。"""
        assert ".txt" not in SUPPORTED_EXTENSIONS
        assert ".html" not in SUPPORTED_EXTENSIONS
