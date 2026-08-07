"""PDF 合同解析（Section 1）。

使用 PyMuPDF 提取每页文本；扫描件页面自动回退 OCR。
"""

from __future__ import annotations

import logging
from io import BytesIO
from pathlib import Path

import fitz  # PyMuPDF

from ..core.models import PageSpan
from .exceptions import EncryptedPDFError, OCRFailureError
from .ocr import DEFAULT_OCR_LANG, ocr_image, preprocess_for_ocr

logger = logging.getLogger(__name__)

# PyMuPDF 文本提取参数
TEXT_EXTRACTION_FLAGS = (
    fitz.TEXT_PRESERVE_WHITESPACE
    | fitz.TEXT_MEDIABOX_CLIP
)


def _render_page_to_image(page: fitz.Page) -> bytes:
    """将 PDF 页面渲染为 PNG 字节流（300 DPI）。"""
    pix = page.get_pixmap(dpi=300)
    return pix.tobytes("png")


def _page_has_extractable_text(page: fitz.Page, min_chars: int = 10) -> bool:
    """判断页面是否有足够的可提取文本。

    少量乱码/噪声字符（如页码、水印）不算有效文本。
    """
    text = page.get_text("text", flags=TEXT_EXTRACTION_FLAGS).strip()
    # 去掉纯数字/符号的噪声行后，检查是否还有实质性内容
    meaningful = [line for line in text.splitlines()
                  if _looks_like_text(line)]
    return len("".join(meaningful)) >= min_chars


def _looks_like_text(line: str) -> bool:
    """判断一行文字是否像自然语言文本（而非页码/页眉等噪声）。"""
    stripped = line.strip()
    if not stripped:
        return False
    # 纯数字/标点 → 噪声
    alpha = sum(1 for c in stripped if c.isalpha())
    return alpha >= 3 or any('一' <= c <= '鿿' for c in stripped)


def parse_pdf(
    file_path: Path,
    *,
    ocr_lang: str = DEFAULT_OCR_LANG,
) -> tuple[str, list[PageSpan], bool]:
    """解析 PDF 合同文件。

    Args:
        file_path: PDF 文件路径
        ocr_lang: Tesseract 语言代码

    Returns:
        (full_text, page_spans, is_ocr) 三元组：
        - full_text: 全文文本（原始，不做清洗）
        - page_spans: 每页的 char_span 映射
        - is_ocr: 是否有页面使用了 OCR（下游按 0.4 降权传导）

    Raises:
        EncryptedPDFError: PDF 已加密
        OCRFailureError: 所有页面 OCR 均失败
    """
    try:
        doc = fitz.open(str(file_path))
    except Exception as exc:
        msg = str(exc).lower()
        if "password" in msg or "encrypted" in msg:
            raise EncryptedPDFError(str(file_path)) from exc
        raise

    if doc.needs_pass:
        doc.close()
        raise EncryptedPDFError(str(file_path))

    page_count = doc.page_count

    try:
        pages_text: list[str] = []
        page_spans: list[PageSpan] = []
        ocr_pages: list[int] = []
        full_text = ""

        for page_num in range(page_count):
            page = doc[page_num]
            display_num = page_num + 1

            if _page_has_extractable_text(page):
                text = page.get_text("text", flags=TEXT_EXTRACTION_FLAGS).strip()
            else:
                logger.info("第 %d 页无可提取文本，回退 OCR", display_num)
                try:
                    img_bytes = _render_page_to_image(page)
                    from PIL import Image
                    img = Image.open(BytesIO(img_bytes))
                    processed = preprocess_for_ocr(img)
                    text = ocr_image(processed, lang=ocr_lang)
                    ocr_pages.append(display_num)
                except Exception:
                    logger.exception("第 %d 页 OCR 失败", display_num)
                    text = ""

            # 累积偏移
            if full_text:
                full_text += "\n"
            char_start = len(full_text)
            full_text += text
            char_end = len(full_text)

            pages_text.append(text)
            page_spans.append(PageSpan(
                page=display_num,
                char_start=char_start,
                char_end=char_end,
            ))
    finally:
        doc.close()

    # 如果没有任何页面提取出文本（包括 OCR），视为 OCR 全失败
    total_text = "".join(pages_text).strip()
    if not total_text:
        raise OCRFailureError(str(file_path))

    is_ocr = len(ocr_pages) > 0
    if is_ocr:
        logger.warning(
            "PDF 包含 %d 页 OCR 内容（共 %d 页），下游将按 0.4 降权",
            len(ocr_pages), page_count,
        )

    return full_text, page_spans, is_ocr
