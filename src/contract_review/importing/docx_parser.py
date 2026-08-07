"""DOCX 合同解析（Section 1）。

使用 python-docx 逐段落/表格提取文本。

.. note::
    DOCX 格式不保存渲染后的物理页码。解析器通过显式分页符（``）
    和段落顺序推断逻辑页，但页码映射为近似值，不应依赖其做精确定位。
"""

from __future__ import annotations

import logging
from pathlib import Path
from xml.etree import ElementTree

from docx import Document
from docx.oxml.ns import qn

from ..core.models import PageSpan
from .exceptions import UnsupportedFormatError

logger = logging.getLogger(__name__)

# ── DOCX XML 常量 ──────────────────────────────────────────────────────────
# python-docx 不直接暴露分页符检测 API，需通过 XML 查询
XPATH_PAGE_BREAK = f".//{qn('w:br')}[@{qn('w:type')}='page']"
XPATH_SECT_BREAK = f".//{qn('w:sectPr')}"


def _has_page_break(paragraph_xml: ElementTree.Element) -> bool:
    """检查段落中是否包含显式分页符。"""
    return len(paragraph_xml.findall(XPATH_PAGE_BREAK)) > 0


def _extract_cell_text(cell) -> str:
    """提取单个表格单元格的纯文本，多段落用空格拼接。"""
    paras = [p.text.strip() for p in cell.paragraphs if p.text and p.text.strip()]
    return " ".join(paras)


def _build_table_markdown(table) -> str:
    """将 docx 表格转为 Markdown 表格字符串。

    对齐信息不可靠，使用左对齐作为默认。
    """
    rows = table.rows
    if not rows:
        return ""

    lines: list[str] = []
    for row_idx, row in enumerate(rows):
        cells = [_extract_cell_text(cell) for cell in row.cells]
        lines.append("| " + " | ".join(cells) + " |")
        if row_idx == 0:
            lines.append("| " + " | ".join(["---"] * len(cells)) + " |")

    return "\n".join(lines)


def parse_docx(file_path: Path) -> tuple[str, list[PageSpan], bool]:
    """解析 DOCX 合同文件。

    Args:
        file_path: .docx 文件路径

    Returns:
        (full_text, page_spans, is_ocr) 三元组：
        - full_text: 全文文本（段落/表格混合）
        - page_spans: 逻辑页映射（基于显式分页符）
        - is_ocr: DOCX 永不触发 OCR → 固定 False

    Raises:
        UnsupportedFormatError: 文件不是有效 DOCX
    """
    try:
        doc = Document(str(file_path))
    except Exception as exc:
        raise UnsupportedFormatError(file_path.suffix) from exc

    full_text = ""
    page_spans: list[PageSpan] = []
    current_page = 1
    page_char_start = 0

    # DOCX 的 paragraph/table 混合迭代
    # python-docx 的 Document 对象支持直接迭代 body 子元素
    try:
        body = doc.element.body
    except AttributeError:
        body = None

    # ── 使用 iter_inner_content 思路：按出现顺序处理 ──
    # 简化方案：先遍历 paragraphs，表格通过 doc.tables 单独处理
    # 但这会丢失段落与表格的穿插顺序。
    #
    # 正确方案：迭代 document body 的子元素，按出现顺序分派。
    if body is not None:
        for child in body:
            tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag

            if tag == "p":
                # ── 段落 ──
                para_text = _extract_paragraph_text(child)

                # 检测分页符
                if _has_page_break(child) and full_text:
                    # 收尾当前页
                    page_spans.append(PageSpan(
                        page=current_page,
                        char_start=page_char_start,
                        char_end=len(full_text),
                    ))
                    current_page += 1
                    page_char_start = len(full_text) + 1  # +1 for the joining \n

                if para_text:
                    if full_text:
                        full_text += "\n"
                    full_text += para_text

            elif tag == "tbl":
                # ── 表格 ──
                # 需要从 XML 重建 docx.table.Table 对象
                from docx.table import Table
                table = Table(child, doc)
                md_table = _build_table_markdown(table)
                if md_table:
                    if full_text:
                        full_text += "\n\n"
                    full_text += md_table
    else:
        # 回退：仅处理段落
        for para in doc.paragraphs:
            para_text = para.text.strip()
            if para_text:
                if full_text:
                    full_text += "\n"
                full_text += para_text

    # 收尾最后一页
    page_spans.append(PageSpan(
        page=current_page,
        char_start=page_char_start,
        char_end=len(full_text),
    ))

    if not full_text.strip():
        logger.warning("DOCX 文件未提取到任何文本: %s", file_path)

    return full_text, page_spans, False  # DOCX 永不为 OCR


def _extract_paragraph_text(para_xml) -> str:
    """从段落 XML 元素中提取纯文本。

    处理 run 级文本和内联换行符。
    """
    parts: list[str] = []
    for elem in para_xml.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag == "t":  # w:t — text run
            parts.append(elem.text or "")
        elif tag == "br":  # w:br — line break
            parts.append("\n")
        elif tag == "tab":  # w:tab — tab character
            parts.append("\t")
    return "".join(parts).strip()
