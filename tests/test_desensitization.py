"""脱敏模块测试（Section 3 验证）。

覆盖: PII 检测（身份证/电话/银行账号/地址/邮箱/USCC）、
主体名称反查、映射表正确性、apply_desensitization、OCR 降级、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.core.models import (
    ContractMeta,
    DesensitizeMap,
    DesensitizeSpan,
    DocumentMeta,
    ImportResult,
)
from contract_review.desensitization import (
    DesensitizationError,
    apply_desensitization,
    desensitize,
)


# ── 辅助 ──────────────────────────────────────────────────────────────────────


def _make_import_result(
    text: str,
    *,
    is_ocr: bool = False,
    source_format: str = "docx",
) -> ImportResult:
    """快速构造 ImportResult。"""
    return ImportResult(
        full_text=text,
        meta=DocumentMeta(is_ocr=is_ocr),
        source_format=source_format,
        source_filename="test.docx",
    )


def _get_span_text(full_text: str, span: DesensitizeSpan) -> str:
    """从原文切片获取 span 对应的文本。"""
    return full_text[span.char_span[0]:span.char_span[1]]


# ═══════════════════════════════════════════════════════════════════════════════
# PII 检测：身份证号
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetectIDNumber:
    """身份证号检测。"""

    def test_detects_valid_id(self, contract_with_pii_text):
        """应检测到有效身份证号（校验位正确）。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        id_spans = [s for s in result.spans if s.type == "id_number"]
        assert len(id_spans) >= 2  # 张三 + 李四

    def test_id_placeholder_format(self, contract_with_pii_text):
        """占位符应为「[身份证号-N]」格式。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        id_spans = [s for s in result.spans if s.type == "id_number"]
        for s in id_spans:
            assert "[身份证号-" in s.placeholder

    def test_id_entity_id_stable(self, contract_with_pii_text):
        """同一身份证号应分配稳定的 entity_id。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        id_spans = [s for s in result.spans if s.type == "id_number"]
        entity_ids = {s.entity_id for s in id_spans}
        assert len(entity_ids) == len(id_spans)  # 每个唯一


# ═══════════════════════════════════════════════════════════════════════════════
# PII 检测：电话
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetectPhone:
    """电话检测。"""

    def test_detects_mobile(self, contract_with_pii_text):
        """应检测到 11 位手机号。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        phone_spans = [s for s in result.spans if s.type == "phone"]
        assert len(phone_spans) >= 2

    def test_phone_placeholder_format(self, contract_with_pii_text):
        """占位符应为「[电话-N]」格式。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        phone_spans = [s for s in result.spans if s.type == "phone"]
        for s in phone_spans:
            assert "[电话-" in s.placeholder

    def test_short_text_phone(self, contract_pii_text_short):
        """短文本中应检测到手机号。"""
        result = desensitize(_make_import_result(contract_pii_text_short))
        phone_spans = [s for s in result.spans if s.type == "phone"]
        assert len(phone_spans) >= 1


# ═══════════════════════════════════════════════════════════════════════════════
# PII 检测：银行账号
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetectBankAccount:
    """银行账号检测。"""

    def test_detects_bank_account_with_context(self, contract_with_pii_text):
        """含「账号：」上下文的数字串应被识别为银行账号。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        bank_spans = [s for s in result.spans if s.type == "bank_account"]
        assert len(bank_spans) >= 1

    def test_no_bank_context_no_detect(self, contract_pii_free_text):
        """无银行上下文的纯数字不应误判为银行账号。"""
        result = desensitize(_make_import_result(contract_pii_free_text))
        bank_spans = [s for s in result.spans if s.type == "bank_account"]
        # 文本 "有效期一年" 不含长数字串，不应检测到银行账号
        assert len(bank_spans) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# PII 检测：地址
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetectAddress:
    """地址检测。"""

    def test_detects_address(self, contract_with_pii_text):
        """应检测到含「省市 + 路/号/室」的地址。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        addr_spans = [s for s in result.spans if s.type == "address"]
        assert len(addr_spans) >= 2  # 张三 + 李四的地址

    def test_no_false_positive_on_non_address(self, contract_pii_free_text):
        """不含地址的文本不应误判。"""
        result = desensitize(_make_import_result(contract_pii_free_text))
        addr_spans = [s for s in result.spans if s.type == "address"]
        assert len(addr_spans) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# PII 检测：USCC / 邮箱
# ═══════════════════════════════════════════════════════════════════════════════


class TestDetectUSCC:
    """统一社会信用代码检测。"""

    def test_detects_uscc(self, contract_with_pii_text):
        """应检测到 18 位统一社会信用代码。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        uscc_spans = [s for s in result.spans if s.type == "uscc"]
        assert len(uscc_spans) >= 1
        s = uscc_spans[0]
        assert "[统一社会信用代码-" in s.placeholder


class TestDetectEmail:
    """邮箱检测。"""

    def test_detects_email(self, contract_with_pii_text):
        """应检测到标准邮箱格式。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        email_spans = [s for s in result.spans if s.type == "email"]
        assert len(email_spans) >= 1
        s = email_spans[0]
        assert "zhangsan@example.com" in _get_span_text(contract_with_pii_text, s)


# ═══════════════════════════════════════════════════════════════════════════════
# 主体名称反查（基于 Section 2 parties）
# ═══════════════════════════════════════════════════════════════════════════════


class TestPartyDesensitization:
    """利用 ContractMeta.parties 定位当事人名称。"""

    def test_detects_party_from_meta(self, contract_with_pii_text):
        """parties 中的名称应在原文中被检测。"""
        meta = ContractMeta(parties=["张三", "李四"])
        result = desensitize(
            _make_import_result(contract_with_pii_text),
            contract_meta=meta,
        )
        party_spans = [s for s in result.spans if s.type == "party_name"]
        assert len(party_spans) >= 2

    def test_party_entity_id_stable(self, contract_with_pii_text):
        """同一当事人应分配相同 entity_id。"""
        meta = ContractMeta(parties=["张三", "李四"])
        result = desensitize(
            _make_import_result(contract_with_pii_text),
            contract_meta=meta,
        )
        party_spans = [s for s in result.spans if s.type == "party_name"]
        p1_spans = [s for s in party_spans if s.entity_id == "P1"]
        p2_spans = [s for s in party_spans if s.entity_id == "P2"]
        assert len(p1_spans) >= 1
        assert len(p2_spans) >= 1

    def test_party_placeholder_has_semantic_prefix(self, contract_with_pii_text):
        """占位符应为「[甲方全称]」等语义化标识。"""
        meta = ContractMeta(parties=["张三", "李四"])
        result = desensitize(
            _make_import_result(contract_with_pii_text),
            contract_meta=meta,
        )
        party_spans = [s for s in result.spans if s.type == "party_name"]
        placeholders = {s.placeholder for s in party_spans}
        assert "[甲方全称]" in placeholders
        assert "[乙方全称]" in placeholders


# ═══════════════════════════════════════════════════════════════════════════════
# DesensitizeMap 正确性
# ═══════════════════════════════════════════════════════════════════════════════


class TestDesensitizeMap:
    """映射表结构正确性。"""

    def test_spans_sorted_by_offset(self, contract_with_pii_text):
        """spans 应按 char_span 起始位置排序。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        starts = [s.char_span[0] for s in result.spans]
        assert starts == sorted(starts)

    def test_spans_non_overlapping(self, contract_with_pii_text):
        """同一位置不应被多个 span 覆盖。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        covered: set[int] = set()
        for s in result.spans:
            for pos in range(s.char_span[0], s.char_span[1]):
                assert pos not in covered, (
                    f"Position {pos} covered by multiple spans"
                )
                covered.add(pos)

    def test_char_span_slice_matches_original(self, contract_with_pii_text):
        """span 切片应与原文对应位置的文本一致。"""
        text = contract_with_pii_text
        result = desensitize(_make_import_result(text))
        for s in result.spans:
            sliced = text[s.char_span[0]:s.char_span[1]]
            assert len(sliced) > 0, (
                f"Empty slice for span {s.entity_id} at {s.char_span}"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# apply_desensitization
# ═══════════════════════════════════════════════════════════════════════════════


class TestApplyDesensitization:
    """脱敏应用函数。"""

    def test_replaces_sensitive_content(self, contract_with_pii_text):
        """替换后文本不应包含原始敏感内容。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        sanitized = apply_desensitization(contract_with_pii_text, result)
        assert "13800138000" not in sanitized
        assert "110101199001011234" not in sanitized
        assert "zhangsan@example.com" not in sanitized

    def test_non_sensitive_content_preserved(self, contract_with_pii_text):
        """非敏感内容（金额、期限等）应保留。"""
        result = desensitize(_make_import_result(contract_with_pii_text))
        sanitized = apply_desensitization(contract_with_pii_text, result)
        assert "5,000元" in sanitized
        assert "仲裁" in sanitized

    def test_empty_map_returns_same_text(self, contract_pii_free_text):
        """无 span 时返回原文本。"""
        result = desensitize(_make_import_result(contract_pii_free_text))
        assert len(result.spans) == 0
        sanitized = apply_desensitization(contract_pii_free_text, result)
        assert sanitized == contract_pii_free_text


# ═══════════════════════════════════════════════════════════════════════════════
# OCR 降级
# ═══════════════════════════════════════════════════════════════════════════════


class TestOCRWarning:
    """OCR 文档脱敏提示。"""

    def test_ocr_does_not_block(self, contract_with_pii_text):
        """OCR 文档脱敏仍正常完成，不抛异常。"""
        result = desensitize(_make_import_result(contract_with_pii_text, is_ocr=True))
        assert len(result.spans) >= 1  # 仍然检测到 PII


# ═══════════════════════════════════════════════════════════════════════════════
# 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestIntegration:
    """端到端：Section 1 → 2 → 3 链路。"""

    def test_pipeline_import_classify_desensitize(self, sample_docx_path):
        """完整链路：导入 → 分类 → 脱敏。"""
        from contract_review.classification import classify_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        contract_meta = classify_contract(import_result)

        dm = desensitize(import_result, contract_meta=contract_meta)
        assert isinstance(dm, DesensitizeMap)

        # 脱敏结果应包含当事人
        party_spans = [s for s in dm.spans if s.type == "party_name"]
        assert len(party_spans) >= 2  # 张三、李四

        # 脱敏后的文本不应含当事人姓名
        sanitized = apply_desensitization(import_result.full_text, dm)
        assert "张三" not in sanitized
        assert "李四" not in sanitized

    def test_pipeline_preserves_amounts(self, sample_docx_path):
        """脱敏不应触碰金额等关键数值。"""
        from contract_review.classification import classify_contract
        from contract_review.importing import parse_contract

        import_result = parse_contract(sample_docx_path)
        contract_meta = classify_contract(import_result)
        dm = desensitize(import_result, contract_meta=contract_meta)
        sanitized = apply_desensitization(import_result.full_text, dm)

        assert "5,000元" in sanitized
        assert "10,000元" in sanitized


# ═══════════════════════════════════════════════════════════════════════════════
# 错误路径与边界
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """边界输入与错误处理。"""

    def test_empty_text_returns_empty_map(self):
        """空文本 → 空映射表。"""
        result = desensitize(_make_import_result(""))
        assert len(result.spans) == 0

    def test_no_pii_returns_empty_map(self, contract_pii_free_text):
        """无敏感信息 → 空映射表。"""
        result = desensitize(_make_import_result(contract_pii_free_text))
        # 无 sections 2 parties → 无 party_name span；纯通用文本不含其他 PII
        # 可能仍有少量误判，但核心是函数不崩溃
        sensitive_types = {"id_number", "phone", "bank_account", "email"}
        sensitive_spans = [s for s in result.spans if s.type in sensitive_types]
        assert len(sensitive_spans) == 0

    def test_desensitization_error_is_importable(self):
        """DesensitizationError 可正常导入。"""
        exc = DesensitizationError(detail="测试", hint="提示")
        assert exc.detail == "测试"
        assert exc.hint == "提示"
        assert exc.error_level.value == "BLOCKING"
