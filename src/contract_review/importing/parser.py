"""合同文件导入主入口（Section 1）。

按扩展名分发到对应解析器，统一返回 ImportResult。
"""

from __future__ import annotations

import logging
from pathlib import Path

from ..core.models import DocumentMeta, ImportResult, ReviewScenario, Stance
from .docx_parser import parse_docx
from .exceptions import OCRFailureError, UnsupportedFormatError
from .ocr import DEFAULT_OCR_LANG, ocr_image_from_bytes
from .pdf_parser import parse_pdf

logger = logging.getLogger(__name__)

# 支持的扩展名
PDF_EXTENSIONS = {".pdf"}
DOCX_EXTENSIONS = {".docx", ".doc"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}
SUPPORTED_EXTENSIONS = PDF_EXTENSIONS | DOCX_EXTENSIONS | IMAGE_EXTENSIONS


def parse_contract(
    file_path: Path | str,
    *,
    stance: Stance | str = Stance.NEUTRAL,
    sign_date: str | None = None,
    perform_place: str | None = None,
    review_scenario: ReviewScenario | str = ReviewScenario.NEW,
    ocr_lang: str = DEFAULT_OCR_LANG,
) -> ImportResult:
    """解析合同文件，返回统一的 ImportResult。

    Args:
        file_path: 合同文件路径（PDF / DOCX / 图片）
        stance: 审查立场（甲方 / 乙方 / 中立）
        sign_date: 合同签订日期（YYYY-MM-DD）
        perform_place: 合同履行地
        review_scenario: 审查场景（存量旧合同 / 待签新合同）
        ocr_lang: OCR 语言代码（仅对图片和扫描件生效）

    Returns:
        ImportResult 包含 full_text、page_map、meta 等字段

    Raises:
        UnsupportedFormatError: 不支持的文件格式
        EncryptedPDFError: PDF 已加密
        OCRFailureError: 图片/扫描件无法识别文本
    """
    file_path = Path(file_path)
    ext = file_path.suffix.lower()

    # 先校验格式，再检查文件存在——确保 .txt 等不支持格式报 UnsupportedFormatError
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(ext)

    if not file_path.exists():
        raise FileNotFoundError(f"合同文件不存在: {file_path}")

    # 规范化枚举
    if isinstance(stance, str):
        stance = Stance(stance)
    if isinstance(review_scenario, str):
        review_scenario = ReviewScenario(review_scenario)

    source_format: str
    full_text: str
    page_map: list
    is_ocr: bool

    # ── 按格式分发 ──
    if ext in PDF_EXTENSIONS:
        source_format = "pdf"
        full_text, page_map, is_ocr = parse_pdf(file_path, ocr_lang=ocr_lang)

    elif ext in DOCX_EXTENSIONS:
        source_format = "docx"
        full_text, page_map, is_ocr = parse_docx(file_path)

    elif ext in IMAGE_EXTENSIONS:
        source_format = "image"
        data = file_path.read_bytes()
        try:
            full_text = ocr_image_from_bytes(data, lang=ocr_lang)
        except Exception as exc:
            raise OCRFailureError(str(file_path)) from exc

        if not full_text.strip():
            raise OCRFailureError(str(file_path))

        is_ocr = True
        # 单图片映射为单页
        from ..core.models import PageSpan
        page_map = [PageSpan(page=1, char_start=0, char_end=len(full_text))]

    else:
        raise UnsupportedFormatError(ext)  # 防御性编码

    # ── 构建元数据 ──
    meta = DocumentMeta(
        is_ocr=is_ocr,
        stance=stance,
        sign_date=sign_date,
        perform_place=perform_place,
        review_scenario=review_scenario,
    )

    logger.info(
        "合同导入完成: %s | 格式=%s | 页数=%d | 字数=%d | OCR=%s",
        file_path.name, source_format, len(page_map), len(full_text), is_ocr,
    )

    return ImportResult(
        full_text=full_text,
        page_map=page_map,
        meta=meta,
        source_filename=file_path.name,
        source_format=source_format,
    )
