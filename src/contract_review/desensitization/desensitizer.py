"""合同信息脱敏主入口（Section 3）。

视图层非破坏性设计：检测全文中的敏感信息，生成 DesensitizeMap 映射表。
不修改原文 full_text，不影响 offset 定位。
"""

from __future__ import annotations

import logging
import re

from ..core.models import ContractMeta, DesensitizeMap, DesensitizeSpan, ImportResult
from .exceptions import DesensitizationError
from .patterns import (
    ADDRESS_LOOSE_PATTERN,
    ADDRESS_PATTERN,
    BANK_ACCOUNT_PATTERN,
    EMAIL_PATTERN,
    ID_NUMBER_PATTERN,
    LANDLINE_PHONE_PATTERN,
    MOBILE_PHONE_PATTERN,
    USCC_PATTERN,
    has_bank_context,
    validate_id_checksum,
)

logger = logging.getLogger(__name__)

# ── entity_id 计数器 ──────────────────────────────────────────────────────────

# 主体名称的语义占位符映射（保持 human-readable）
_PARTY_PLACEHOLDERS = [
    "[甲方全称]", "[乙方全称]", "[丙方全称]",
    "[丁方全称]", "[戊方全称]", "[己方全称]",
]


def desensitize(
    import_result: ImportResult,
    *,
    contract_meta: ContractMeta | None = None,
) -> DesensitizeMap:
    """检测全文中敏感信息，生成脱敏映射表。不修改原文。

    Args:
        import_result: Section 1 产出的 ImportResult
        contract_meta: Section 2 产出的 ContractMeta（用于定位当事人名称）

    Returns:
        DesensitizeMap 包含所有检测到的敏感信息 span

    Raises:
        DesensitizationError: 脱敏过程发生致命错误（BLOCKING）
    """
    full_text = import_result.full_text
    is_ocr = import_result.meta.is_ocr

    if not full_text:
        return DesensitizeMap()

    spans: list[DesensitizeSpan] = []
    counters: dict[str, int] = {}  # type → count
    seen_spans: set[tuple[int, int]] = set()  # 避免重叠 span

    def _add_span(start: int, end: int, pii_type: str, placeholder: str, entity_id: str) -> None:
        """添加 span，标记已覆盖位置。重叠检测在后处理中完成。"""
        span_key = (start, end)
        if span_key in seen_spans:
            return
        seen_spans.add(span_key)
        counters[pii_type] = counters.get(pii_type, 0) + 1
        spans.append(DesensitizeSpan(
            char_span=(start, end),
            type=pii_type,
            placeholder=placeholder,
            entity_id=entity_id,
        ))

    try:
        # ── 1. 身份证号 ──
        for m in ID_NUMBER_PATTERN.finditer(full_text):
            id_str = m.group(1)
            if validate_id_checksum(id_str):
                n = counters.get("id_number", 0) + 1
                _add_span(m.start(1), m.end(1), "id_number",
                          f"[身份证号-{n}]", f"ID{n}")

        # ── 2. 手机号 ──
        for m in MOBILE_PHONE_PATTERN.finditer(full_text):
            n = counters.get("phone", 0) + 1
            _add_span(m.start(1), m.end(1), "phone",
                      f"[电话-{n}]", f"PH{n}")

        # ── 3. 固话（排除已被手机号匹配的 span） ──
        for m in LANDLINE_PHONE_PATTERN.finditer(full_text):
            span_key = (m.start(1), m.end(1))
            if span_key not in seen_spans:
                n = counters.get("phone", 0) + 1
                _add_span(m.start(1), m.end(1), "phone",
                          f"[电话-{n}]", f"PH{n}")

        # ── 4. 统一社会信用代码 ──
        for m in USCC_PATTERN.finditer(full_text):
            n = counters.get("uscc", 0) + 1
            _add_span(m.start(1), m.end(1), "uscc",
                      f"[统一社会信用代码-{n}]", f"UC{n}")

        # ── 5. 邮箱 ──
        for m in EMAIL_PATTERN.finditer(full_text):
            n = counters.get("email", 0) + 1
            _add_span(m.start(1), m.end(1), "email",
                      f"[邮箱-{n}]", f"EM{n}")

        # ── 6. 银行账号（16-19 位数字，排除身份证号 span） ──
        for m in BANK_ACCOUNT_PATTERN.finditer(full_text):
            span_key = (m.start(1), m.end(1))
            if span_key in seen_spans:
                continue
            # 排除身份证号长度（18 位）
            if len(m.group(1)) == 18:
                continue
            # 检查银行上下文
            if has_bank_context(full_text, m.start(1)):
                n = counters.get("bank_account", 0) + 1
                _add_span(m.start(1), m.end(1), "bank_account",
                          f"[银行账号-{n}]", f"B{n}")

        # ── 7. 地址 ──
        for pattern in (ADDRESS_PATTERN, ADDRESS_LOOSE_PATTERN):
            for m in pattern.finditer(full_text):
                span_text = m.group(0)
                span_key = (m.start(), m.end())
                if span_key in seen_spans:
                    continue
                # 地址至少 6 个字符且含中文字符
                if len(span_text) >= 6 and re.search(r"[一-鿿]", span_text):
                    n = counters.get("address", 0) + 1
                    _add_span(m.start(), m.end(), "address",
                              f"[地址-{n}]", f"A{n}")

        # ── 8. 主体名称（基于 Section 2 parties） ──
        if contract_meta and contract_meta.parties:
            _desensitize_parties(full_text, contract_meta.parties, _add_span)

    except Exception as exc:
        raise DesensitizationError(
            detail=f"脱敏过程异常: {exc}",
            hint="请检查合同文本是否包含非标准字符或编码问题",
        ) from exc

    # ── 去重：移除重叠 span（保留更长的）──
    spans = _deduplicate_overlapping(spans)

    # ── 按 char_span 起始位置排序 ──
    spans.sort(key=lambda s: s.char_span[0])

    # ── OCR 文档警告（Section 0.4）──
    if is_ocr:
        logger.warning(
            "OCR 文档脱敏可能存在漏识别（共 %d 条 PII span），"
            "建议人工核对", len(spans),
        )

    logger.info(
        "脱敏完成: %d 条 PII span | OCR=%s | 类型分布: %s",
        len(spans), is_ocr,
        {t: c for t, c in counters.items()},
    )

    return DesensitizeMap(spans=spans)


def _desensitize_parties(
    full_text: str,
    parties: list[str],
    add_span,
) -> None:
    """在全文定位当事人名称并生成脱敏 span。

    按 Section 2 已抽取的 parties 列表反查原文，
    分配稳定的 entity_id（P1, P2, …）和语义占位符。
    """
    assigned: dict[str, str] = {}  # party_name → entity_id

    for i, party_name in enumerate(parties):
        if party_name in assigned:
            continue
        entity_id = f"P{i + 1}"
        placeholder = _PARTY_PLACEHOLDERS[i] if i < len(_PARTY_PLACEHOLDERS) else f"[当事人{i + 1}]"
        assigned[party_name] = entity_id

        # 在原文中查找该主体名称的所有出现位置
        pos = 0
        while True:
            idx = full_text.find(party_name, pos)
            if idx == -1:
                break
            # 排除该位置已被其他 span 覆盖（由 add_span 内部去重）
            add_span(idx, idx + len(party_name), "party_name",
                     placeholder, entity_id)
            pos = idx + len(party_name)


def _deduplicate_overlapping(spans: list[DesensitizeSpan]) -> list[DesensitizeSpan]:
    """移除重叠的 span，保留更长的。优先级：非 address > address。"""
    if len(spans) <= 1:
        return spans

    # 按 (start, -length) 排序：同起点时更长的先处理
    sorted_spans = sorted(spans, key=lambda s: (s.char_span[0], -(s.char_span[1] - s.char_span[0])))

    result: list[DesensitizeSpan] = []
    for s in sorted_spans:
        s_start, s_end = s.char_span
        overlaps = False
        for existing in result:
            e_start, e_end = existing.char_span
            if s_start < e_end and s_end > e_start:
                # 有重叠 → address 类型让位给非 address
                if s.type == "address" and existing.type != "address":
                    overlaps = True
                    break
                if s.type != "address" and existing.type == "address":
                    # 移除旧的 address，保留新的非 address
                    result.remove(existing)
                    break
                # 同类型 → 保留更长的
                s_len = s_end - s_start
                e_len = e_end - e_start
                if s_len <= e_len:
                    overlaps = True
                    break
                else:
                    result.remove(existing)
                    break
        if not overlaps:
            result.append(s)

    return result


def apply_desensitization(
    text: str,
    desensitize_map: DesensitizeMap,
) -> str:
    """按映射表对文本做即时替换，用于送 LLM/外部 API/写日志/入缓存前。

    替换方式：从后往前替换，保证 offset 不变。
    替换后文本长度可能变化（占位符与原文字长度可能不同），
    但 spans 中记录的 char_span 基于原始 text，不受影响。

    Args:
        text: 原始文本（通常为 full_text）
        desensitize_map: 脱敏映射表

    Returns:
        替换后的文本
    """
    if not desensitize_map.spans:
        return text

    # 从后往前替换，避免前部替换导致后部 offset 偏移
    result = list(text)
    for span in reversed(desensitize_map.spans):
        start, end = span.char_span
        # 边界检查
        if start < 0 or end > len(result):
            logger.warning("脱敏 span 越界: (%d, %d), text_len=%d", start, end, len(result))
            continue
        placeholder = span.placeholder
        result[start:end] = list(placeholder)

    return "".join(result)
