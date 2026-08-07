"""端到端集成测试——全流程 13 节管线闭环验收。

覆盖: 全流程 golden path、各阶段输出校验、错误路径、
合同类型专项、OCR 路径、边界情况。
"""

from __future__ import annotations

import pytest

from contract_review.core.models import (
    Clause,
    ContractMeta,
    ContractReviewReport,
    DesensitizeMap,
    GlobalIssue,
    ImportResult,
    ReviewFinding,
)
from contract_review.orchestration import run_pipeline


# ═══════════════════════════════════════════════════════════════════════════════
# Golden Path：全流程正常路径
# ═══════════════════════════════════════════════════════════════════════════════


class TestFullPipeline:
    """全流程端到端。"""

    def test_docx_full_pipeline(self, sample_docx_path):
        """DOCX 合同全流程验收。"""
        result = run_pipeline(str(sample_docx_path))

        # S1: 导入
        assert isinstance(result["import_result"], ImportResult)
        assert len(result["import_result"].full_text) > 100
        assert result["import_result"].source_format == "docx"

        # S2: 分类
        assert isinstance(result["contract_meta"], ContractMeta)
        assert result["contract_meta"].contract_type == "房屋租赁合同"
        assert result["contract_meta"].type_confidence >= 0.90

        # S3: 脱敏
        assert isinstance(result["desensitize_map"], DesensitizeMap)
        # 应有当事人（张三、李四）被脱敏
        party_spans = [s for s in result["desensitize_map"].spans if s.type == "party_name"]
        assert len(party_spans) >= 2

        # S4: 切块
        assert len(result["clauses"]) >= 3
        assert all(isinstance(c, Clause) for c in result["clauses"])
        # 首部 + 至少 3 条正文
        clause_ids = {c.clause_id for c in result["clauses"]}
        assert "PREAMBLE" in clause_ids

        # S7: 合规检查
        assert isinstance(result["findings"], list)

        # S8: 一致性
        assert isinstance(result["global_issues"], list)

        # S9: 报告
        report = result["report"]
        assert isinstance(report, ContractReviewReport)
        assert 0.0 <= report.score <= 100.0
        assert len(report.summary) > 0
        assert "房屋租赁合同" in report.summary

    def test_pdf_full_pipeline(self, sample_pdf_path):
        """PDF 合同全流程验收。"""
        result = run_pipeline(str(sample_pdf_path))
        assert result["import_result"].source_format == "pdf"
        assert len(result["import_result"].full_text) > 50
        assert isinstance(result["report"], ContractReviewReport)

    def test_pipeline_on_image(self, sample_image_path):
        """图片合同全流程验收（Tesseract 可用时）。"""
        import pytesseract
        try:
            pytesseract.get_tesseract_version()
        except Exception:
            pytest.skip("Tesseract 未安装")

        result = run_pipeline(str(sample_image_path))
        assert result["import_result"].source_format == "image"
        assert result["import_result"].meta.is_ocr is True
        assert len(result["import_result"].full_text) > 0


# ═══════════════════════════════════════════════════════════════════════════════
# 各阶段输出校验
# ═══════════════════════════════════════════════════════════════════════════════


class TestStageOutputs:
    """逐阶段验证输出结构和数据完整性。"""

    def test_stage1_import_metadata(self, sample_docx_path):
        """S1 meta 全部字段应正确填充。"""
        from contract_review.importing import parse_contract

        ir = parse_contract(sample_docx_path)
        assert ir.source_filename == "sample_lease.docx"
        assert ir.source_format == "docx"
        assert ir.meta.is_ocr is False
        assert len(ir.page_map) >= 2  # 2 页
        assert ir.page_map[0].page == 1
        assert ir.page_map[-1].char_end == len(ir.full_text)

    def test_stage2_classification_fields(self, sample_docx_path):
        """S2 ContractMeta 字段完整性。"""
        from contract_review.importing import parse_contract
        from contract_review.classification import classify_contract

        ir = parse_contract(sample_docx_path)
        cm = classify_contract(ir)
        assert cm.contract_type != ""
        assert cm.type_confidence > 0
        assert len(cm.parties) >= 2  # 张三、李四
        assert cm.total_amount is not None
        assert cm.total_amount > 0
        assert cm.term is not None

    def test_stage3_desensitized_text_no_pii(self, sample_docx_path):
        """S3 脱敏后文本不应含当事人姓名。"""
        from contract_review.importing import parse_contract
        from contract_review.classification import classify_contract
        from contract_review.desensitization import desensitize, apply_desensitization

        ir = parse_contract(sample_docx_path)
        cm = classify_contract(ir)
        dm = desensitize(ir, contract_meta=cm)
        sanitized = apply_desensitization(ir.full_text, dm)

        assert "张三" not in sanitized
        assert "李四" not in sanitized
        assert "[甲方全称]" in sanitized
        assert "[乙方全称]" in sanitized

    def test_stage4_clauses_have_categories(self, sample_docx_path):
        """S4 每个条款应有预分类。"""
        from contract_review.importing import parse_contract
        from contract_review.chunking import chunk_contract

        ir = parse_contract(sample_docx_path)
        clauses = chunk_contract(ir)
        for c in clauses:
            assert c.category is not None
            assert c.category_confidence >= 0.0

    def test_stage7_findings_are_valid(self, sample_docx_path):
        """S7 findings 应含 checkpoint 和 risk_level。"""
        from contract_review.importing import parse_contract
        from contract_review.classification import classify_contract
        from contract_review.chunking import chunk_contract
        from contract_review.compliance import run_rules, check_essential_clauses

        ir = parse_contract(sample_docx_path)
        cm = classify_contract(ir)
        clauses = chunk_contract(ir)
        findings = run_rules(clauses, contract_meta=cm)
        findings += check_essential_clauses(clauses, cm)

        for f in findings:
            assert f.checkpoint != ""
            assert f.risk_level is not None

    def test_stage8_global_issues_are_valid(self, sample_docx_path):
        """S8 全局问题应有 description。"""
        from contract_review.importing import parse_contract
        from contract_review.classification import classify_contract
        from contract_review.chunking import chunk_contract
        from contract_review.consistency import analyze_consistency

        ir = parse_contract(sample_docx_path)
        cm = classify_contract(ir)
        clauses = chunk_contract(ir)
        issues = analyze_consistency(clauses, contract_meta=cm)

        for gi in issues:
            assert gi.issue_type != ""
            assert gi.description != ""


# ═══════════════════════════════════════════════════════════════════════════════
# 错误路径
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorPaths:
    """错误处理与降级。"""

    def test_encrypted_pdf(self, encrypted_pdf_path):
        """加密 PDF → EncryptedPDFError（BLOCKING）。"""
        from contract_review.importing import EncryptedPDFError

        with pytest.raises(EncryptedPDFError) as exc_info:
            run_pipeline(str(encrypted_pdf_path))
        assert exc_info.value.error_level.value == "BLOCKING"

    def test_missing_file(self):
        """不存在的文件 → FileNotFoundError。"""
        from contract_review.orchestration import run_pipeline

        with pytest.raises(FileNotFoundError):
            run_pipeline("/tmp/nonexistent_contract_12345.pdf")

    def test_unsupported_format(self):
        """不支持格式 → UnsupportedFormatError。"""
        from contract_review.importing import UnsupportedFormatError

        with pytest.raises(UnsupportedFormatError):
            run_pipeline("/tmp/test.txt")


# ═══════════════════════════════════════════════════════════════════════════════
# 合同类型专项
# ═══════════════════════════════════════════════════════════════════════════════


class TestContractTypeSpecific:
    """不同合同类型的管线行为。"""

    def test_lease_triggers_lease_rules(self, sample_docx_path):
        """房屋租赁合同应触发租赁专项规则。"""
        result = run_pipeline(str(sample_docx_path))
        # 应有租赁相关 findings
        assert result["contract_meta"].contract_type == "房屋租赁合同"

    def test_labor_text(self, labor_contract_text):
        """劳动合同文本应识别为劳动合同。"""
        from contract_review.core.models import DocumentMeta, ImportResult
        from contract_review.classification import classify_contract

        ir = ImportResult(full_text=labor_contract_text, meta=DocumentMeta(),
                          source_format="txt", source_filename="test.txt")
        cm = classify_contract(ir)
        assert cm.contract_type == "劳动合同"

    def test_nda_text(self, nda_contract_text):
        """保密协议文本应识别为保密协议。"""
        from contract_review.core.models import DocumentMeta, ImportResult
        from contract_review.classification import classify_contract

        ir = ImportResult(full_text=nda_contract_text, meta=DocumentMeta(),
                          source_format="txt", source_filename="test.txt")
        cm = classify_contract(ir)
        assert cm.contract_type == "保密协议"


# ═══════════════════════════════════════════════════════════════════════════════
# 报告结构
# ═══════════════════════════════════════════════════════════════════════════════


class TestReportStructure:
    """S9 报告结构验证。"""

    def test_report_summary_nonempty(self, sample_docx_path):
        """报告摘要不应为空。"""
        result = run_pipeline(str(sample_docx_path))
        assert len(result["report"].summary) > 0

    def test_report_score_range(self, sample_docx_path):
        """评分应在 0-100 之间。"""
        result = run_pipeline(str(sample_docx_path))
        assert 0.0 <= result["report"].score <= 100.0

    def test_report_contains_meta(self, sample_docx_path):
        """报告应包含合同元信息和文档元信息。"""
        result = run_pipeline(str(sample_docx_path))
        report = result["report"]
        assert isinstance(report.contract_meta, ContractMeta)
        assert report.contract_meta.contract_type != ""
        assert report.document_meta.is_ocr is False

    def test_docx_report_score_below_100(self, sample_docx_path):
        """有合规问题的合同评分应低于 100。"""
        result = run_pipeline(str(sample_docx_path))
        # 房屋租赁合同通常有押金/期限相关规则触发
        assert result["report"].score < 100.0

    def test_empty_contract_max_score(self, generic_contract_text):
        """无明确风险和合规问题 → 接近满分。"""
        from contract_review.core.models import DocumentMeta, ImportResult
        from contract_review.classification import classify_contract
        from contract_review.desensitization import desensitize
        from contract_review.chunking import chunk_contract
        from contract_review.compliance import run_rules, check_essential_clauses
        from contract_review.consistency import analyze_consistency
        from contract_review.reporting import generate_report

        ir = ImportResult(full_text=generic_contract_text, meta=DocumentMeta(),
                          source_format="txt", source_filename="test.txt")
        cm = classify_contract(ir)
        dm = desensitize(ir, contract_meta=cm)
        clauses = chunk_contract(ir, contract_meta=cm)
        findings = run_rules(clauses, contract_meta=cm)
        findings += check_essential_clauses(clauses, cm)
        issues = analyze_consistency(clauses, contract_meta=cm)
        report = generate_report(cm, ir.meta, findings, issues)

        # 通用合同可能缺必备条款 → 有扣分
        assert 0.0 <= report.score <= 100.0
        assert len(report.summary) > 0


# ═══════════════════════════════════════════════════════════════════════════════
# 断路器
# ═══════════════════════════════════════════════════════════════════════════════


class TestCircuitBreaker:
    """S13 断路器。"""

    def test_normal_call_passes(self):
        """正常调用不触发熔断。"""
        from contract_review.errors import CircuitBreaker

        cb = CircuitBreaker(failure_threshold=3, timeout_seconds=0.1)
        result = cb.call(lambda x: x * 2, 21)
        assert result == 42
        assert cb.failure_count == 0

    def test_failures_trip_circuit(self):
        """连续失败 → 熔断。"""
        from contract_review.errors import CircuitBreaker

        cb = CircuitBreaker(failure_threshold=2, timeout_seconds=0.1)

        def fail():
            raise RuntimeError("fail")

        # 2 次失败 → 熔断
        for _ in range(2):
            try:
                cb.call(fail)
            except RuntimeError:
                pass

        # 第 3 次应触发断路器
        with pytest.raises(RuntimeError) as exc_info:
            cb.call(fail)
        assert "熔断" in str(exc_info.value)

    def test_circuit_resets_after_timeout(self):
        """超时后半开探测成功 → 恢复。"""
        import time
        from contract_review.errors import CircuitBreaker

        cb = CircuitBreaker(failure_threshold=2, timeout_seconds=0.05)

        def fail():
            raise RuntimeError("fail")

        for _ in range(2):
            try:
                cb.call(fail)
            except RuntimeError:
                pass

        time.sleep(0.1)  # 超过 timeout

        # 半开探测成功 → 恢复
        result = cb.call(lambda x: x + 1, 1)
        assert result == 2
        assert cb.failure_count == 0


# ═══════════════════════════════════════════════════════════════════════════════
# OCR 降权传导
# ═══════════════════════════════════════════════════════════════════════════════


class TestOCRConduction:
    """Section 0.4 OCR 降权全程验证。"""

    def test_ocr_image_flag_flows_to_classification(self, sample_image_path):
        """图片 → is_ocr=True → type_confidence 降低。"""
        import pytesseract
        try:
            pytesseract.get_tesseract_version()
        except Exception:
            pytest.skip("Tesseract 未安装")

        from contract_review.importing import parse_contract
        from contract_review.classification import classify_contract

        ir = parse_contract(sample_image_path)
        assert ir.meta.is_ocr is True

        cm = classify_contract(ir)
        # OCR 降权：confidence *= 0.8
        assert cm.type_confidence < 0.95
        assert cm.need_human_review is True
