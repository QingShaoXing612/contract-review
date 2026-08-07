"""LLM 模块测试——config, client, 分类兜底, 条款抽取。

使用 mock 避免真实 API 调用。
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

from contract_review.core.models import (
    Clause,
    ClauseCategory,
    ContractMeta,
    DocumentMeta,
    ImportResult,
)
from contract_review.llm.config import LLMConfig, get_llm_config


# ═══════════════════════════════════════════════════════════════════════════════
# Config 测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestConfig:
    """LLM 配置加载。"""

    def test_missing_api_key_raises(self, monkeypatch):
        """缺少 DEEPSEEK_API_KEY 时抛 RuntimeError。"""
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
            get_llm_config()

    def test_loads_from_env(self, monkeypatch):
        """从环境变量正确加载配置。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-123")
        monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-chat")

        config = get_llm_config()
        assert config.api_key == "sk-test-123"
        assert config.base_url == "https://api.deepseek.com"
        assert config.model == "deepseek-chat"
        assert config.temperature == 0.1  # default

    def test_default_values(self, monkeypatch):
        """未设置可选变量时使用默认值。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        # 不设置其他变量
        config = get_llm_config()
        assert config.base_url == "https://api.deepseek.com"
        assert config.model == "deepseek-chat"
        assert config.max_tokens == 2048
        assert 0.0 <= config.temperature <= 1.0

    def test_custom_timeout(self, monkeypatch):
        """自定义超时和温度。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        monkeypatch.setenv("DEEPSEEK_TEMPERATURE", "0.3")
        monkeypatch.setenv("DEEPSEEK_TIMEOUT", "30.0")
        config = get_llm_config()
        assert config.temperature == 0.3
        assert config.request_timeout == 30.0


# ═══════════════════════════════════════════════════════════════════════════════
# Client 测试（mock OpenAI SDK）
# ═══════════════════════════════════════════════════════════════════════════════


class TestClient:
    """LLM 客户端。"""

    @pytest.fixture
    def mock_openai(self):
        """Mock OpenAI SDK 实例。"""
        with patch("contract_review.llm.client.OpenAI") as mock_cls:
            yield mock_cls

    @pytest.fixture
    def client(self, mock_openai, monkeypatch):
        """创建测试客户端。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        from contract_review.llm.client import LLMClient

        # 重置单例
        import contract_review.llm.client as client_mod
        client_mod._client = None

        return LLMClient(get_llm_config())

    def test_singleton(self, monkeypatch):
        """get_client 返回单例。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        from contract_review.llm import get_client
        c1 = get_client()
        c2 = get_client()
        assert c1 is c2

    def test_chat_returns_text(self, client, mock_openai):
        """chat() 基础调用返回文本。"""
        # Mock API 响应
        mock_completion = MagicMock()
        mock_completion.choices = [
            MagicMock(message=MagicMock(content="你好，这是回复"))
        ]
        mock_completion.usage = None
        client._openai.chat.completions.create.return_value = mock_completion

        result = client.chat([{"role": "user", "content": "Hello"}])
        assert result == "你好，这是回复"

    def test_chat_json_parses_object(self, client, mock_openai):
        """chat_json() 解析返回的 JSON。"""
        import json
        response_obj = {"contract_type": "房屋租赁合同", "confidence": 0.92, "reason": "文本提及租赁、租金等"}
        mock_completion = MagicMock()
        mock_completion.choices = [
            MagicMock(message=MagicMock(content=json.dumps(response_obj, ensure_ascii=False)))
        ]
        mock_completion.usage = None
        client._openai.chat.completions.create.return_value = mock_completion

        result = client.chat_json([
            {"role": "system", "content": "识别合同类型"},
            {"role": "user", "content": "一份房屋租赁合同..."},
        ])
        assert result["contract_type"] == "房屋租赁合同"
        assert result["confidence"] == 0.92

    def test_chat_json_strips_code_fence(self, client, mock_openai):
        """chat_json() 去掉 markdown code fence。"""
        response_obj = {"result": "ok"}
        mock_completion = MagicMock()
        mock_completion.choices = [
            MagicMock(message=MagicMock(content='```json\n{"result": "ok"}\n```'))
        ]
        mock_completion.usage = None
        client._openai.chat.completions.create.return_value = mock_completion

        result = client.chat_json([{"role": "user", "content": "test"}])
        assert result["result"] == "ok"

    def test_chat_json_invalid_raises(self, client, mock_openai):
        """非 JSON 回复抛 ValueError。"""
        mock_completion = MagicMock()
        mock_completion.choices = [
            MagicMock(message=MagicMock(content="这不是 JSON"))
        ]
        mock_completion.usage = None
        client._openai.chat.completions.create.return_value = mock_completion

        with pytest.raises(ValueError, match="无法解析为 JSON"):
            client.chat_json([{"role": "user", "content": "test"}])


# ═══════════════════════════════════════════════════════════════════════════════
# LLM 分类兜底测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestLLMClassify:
    """_llm_classify() 分类兜底。"""

    def test_returns_type_and_confidence(self, monkeypatch):
        """正常返回合同类型和置信度。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat_json.return_value = {
                "contract_type": "房屋租赁合同",
                "confidence": 0.88,
                "reason": "文本中出现租赁、租金、押金等关键词",
            }
            mock_get_client.return_value = mock_client

            from contract_review.classification.classifier import _llm_classify
            text = "房屋租赁合同\n甲方：张三\n乙方：李四\n第一条 租赁物..."
            ct, conf = _llm_classify(text)

            assert ct == "房屋租赁合同"
            assert 0.0 <= conf <= 1.0
            assert conf == 0.88

    def test_unknown_type_raises(self, monkeypatch):
        """LLM 返回不在列表中的类型时抛 ClassificationError。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat_json.return_value = {
                "contract_type": "火星开发合同",  # 不在列表中
                "confidence": 0.9,
                "reason": "...",
            }
            mock_get_client.return_value = mock_client

            from contract_review.classification.classifier import _llm_classify
            from contract_review.classification.exceptions import ClassificationError

            with pytest.raises(ClassificationError, match="未知合同类型"):
                _llm_classify("一些文本")

    def test_fuzzy_match_type(self, monkeypatch):
        """LLM 返回近似类型时模糊匹配成功。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat_json.return_value = {
                "contract_type": "买卖合同（货物）",
                "confidence": 0.85,
                "reason": "...",
            }
            mock_get_client.return_value = mock_client

            from contract_review.classification.classifier import _llm_classify
            ct, _conf = _llm_classify("买卖合同...")
            # "买卖合同（货物）" contains "买卖合同"
            assert ct == "买卖合同"

    def test_api_error_raises_classification_error(self, monkeypatch):
        """API 调用失败时抛 ClassificationError。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat_json.side_effect = RuntimeError("网络超时")
            mock_get_client.return_value = mock_client

            from contract_review.classification.classifier import _llm_classify
            from contract_review.classification.exceptions import ClassificationError

            with pytest.raises(ClassificationError, match="网络超时"):
                _llm_classify("一些文本")


# ═══════════════════════════════════════════════════════════════════════════════
# classify_contract() use_llm 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestClassifyContractWithLLM:
    """classify_contract(use_llm=True) 集成。"""

    def test_use_llm_false_never_calls_llm(self):
        """use_llm=False（默认）时不调用 LLM。"""
        from contract_review.classification import classify_contract

        ir = ImportResult(
            full_text="保密协议\n甲方：A公司\n乙方：B公司\n第一条 保密信息...",
            meta=DocumentMeta(),
            source_format="txt",
            source_filename="test.txt",
        )
        result = classify_contract(ir, use_llm=False)
        # 正则分类应正常工作
        assert result.contract_type == "保密协议"
        assert result.type_confidence >= 0.95

    def test_use_llm_true_with_high_regex_confidence_skips_llm(self):
        """正则置信度高时不触发 LLM。"""
        from contract_review.classification import classify_contract

        ir = ImportResult(
            full_text="房屋租赁合同\n甲方：张三\n乙方：李四\n第一条 租赁物...",
            meta=DocumentMeta(),
            source_format="txt",
            source_filename="test.txt",
        )
        # 房屋租赁合同 — 标题匹配 confidence=0.95 > 0.55 阈值
        result = classify_contract(ir, use_llm=True)
        # 正则置信度 0.95 > CONFIDENCE_KEYWORD_FALLBACK (0.55)，不触发 LLM
        assert result.contract_type == "房屋租赁合同"
        assert result.type_confidence == 0.95  # 未降权

    def test_use_llm_true_low_confidence_triggers_llm(self, monkeypatch):
        """低置信度时触发 LLM 兜底。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            # LLM 返回更高置信度
            mock_client.chat_json.return_value = {
                "contract_type": "服务合同",
                "confidence": 0.85,
                "reason": "...",
            }
            mock_get_client.return_value = mock_client

            from contract_review.classification import classify_contract

            # 通用合同文本 → 正则可能识别为 "通用合同" 置信度 0.30
            ir = ImportResult(
                full_text="协议\n甲方：公司A\n乙方：公司B\n第一条 服务内容\n第二条 费用...",
                meta=DocumentMeta(),
                source_format="txt",
                source_filename="test.txt",
            )
            result = classify_contract(ir, use_llm=True)
            # LLM 置信度 0.85 > 正则 且 > CONFIDENCE_LLM_MIN (0.70)
            assert result.contract_type == "服务合同"


# ═══════════════════════════════════════════════════════════════════════════════
# parse_clauses() 条款抽取测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestParseClausesWithLLM:
    """LLM 条款抽取。"""

    def _make_clauses(self) -> list[Clause]:
        """创建测试用条款列表。"""
        return [
            Clause(
                clause_id="1", title="第一条 租赁物",
                text="甲方将位于北京市朝阳区的房屋出租给乙方使用，面积100平方米。",
                category=ClauseCategory.GENERAL,
            ),
            Clause(
                clause_id="3", title="第三条 租金",
                text="月租金为人民币5,000元，每季度支付一次。",
                category=ClauseCategory.PAYMENT,
            ),
            Clause(
                clause_id="8", title="第八条 违约责任",
                text="任何一方违约的，应向对方支付相当于两个月租金的违约金。",
                category=ClauseCategory.LIABILITY,
            ),
        ]

    def test_use_llm_false_returns_empty(self):
        """use_llm=False 返回空列表。"""
        from contract_review.parsing import parse_clauses

        clauses = self._make_clauses()
        cm = ContractMeta(contract_type="房屋租赁合同")
        result = parse_clauses(clauses, contract_meta=cm, use_llm=False)
        assert result == []

    def test_use_llm_true_extracts_structure(self, monkeypatch):
        """use_llm=True 成功抽取结构化信息。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat_json.return_value = [
                {
                    "clause_id": "1",
                    "category": "交付与验收",
                    "obligations": ["甲方交付房屋", "乙方使用房屋"],
                    "amounts": [],
                    "deadlines": [],
                    "risks": ["未明确房屋现状"],
                    "confidence": 0.9,
                },
                {
                    "clause_id": "3",
                    "category": "付款与结算",
                    "obligations": ["乙方支付租金"],
                    "amounts": [{"description": "月租金", "value": 5000.0, "currency": "CNY"}],
                    "deadlines": ["每季度首月5日前"],
                    "risks": [],
                    "confidence": 0.92,
                },
                {
                    "clause_id": "8",
                    "category": "违约责任",
                    "obligations": ["违约方支付违约金"],
                    "amounts": [{"description": "违约金", "value": "两个月租金", "currency": "CNY"}],
                    "deadlines": [],
                    "risks": ["违约金金额需明确"],
                    "confidence": 0.88,
                },
            ]
            mock_get_client.return_value = mock_client

            from contract_review.parsing import parse_clauses

            clauses = self._make_clauses()
            cm = ContractMeta(contract_type="房屋租赁合同")
            result = parse_clauses(clauses, contract_meta=cm, use_llm=True)

            assert len(result) == 3
            assert result[0]["clause_id"] == "1"
            assert result[0]["category"] == "交付与验收"
            assert len(result[0]["obligations"]) == 2
            assert result[1]["amounts"][0]["value"] == 5000.0
            assert result[2]["risks"] == ["违约金金额需明确"]

    def test_empty_clauses_returns_empty(self):
        """空条款列表返回空。"""
        from contract_review.parsing import parse_clauses
        result = parse_clauses([], use_llm=True)
        assert result == []

    def test_llm_error_skips_batch(self, monkeypatch):
        """LLM 调用失败时跳过该批，不阻塞整个流程。"""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
        import contract_review.llm.client as client_mod
        client_mod._client = None

        with patch("contract_review.llm.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.chat_json.side_effect = RuntimeError("API 调用失败")
            mock_get_client.return_value = mock_client

            from contract_review.parsing import parse_clauses

            clauses = self._make_clauses()
            cm = ContractMeta(contract_type="房屋租赁合同")
            result = parse_clauses(clauses, contract_meta=cm, use_llm=True)

            # 失败不抛异常，返回空结果
            assert result == []


# ═══════════════════════════════════════════════════════════════════════════════
# Pipeline LLM 集成测试
# ═══════════════════════════════════════════════════════════════════════════════


class TestPipelineWithLLM:
    """run_pipeline(use_llm=True) 端到端。"""

    def test_pipeline_without_llm_unchanged(self):
        """use_llm=False（默认）时管线行为不变。"""
        from contract_review.orchestration import run_pipeline

        # 用纯文本测试——绕过文件 I/O
        import tempfile
        from pathlib import Path

        tmp = Path(tempfile.gettempdir()) / "contract_review_test_fixtures" / "sample_lease.docx"
        if tmp.exists():
            result = run_pipeline(str(tmp), use_llm=False)
            assert "report" in result
            assert "extraction_results" in result
            # 未启用 LLM 时抽取结果为空
            assert result["extraction_results"] == []

    def test_pipeline_result_has_extraction_field(self):
        """管线返回 dict 包含 extraction_results 字段。"""
        import tempfile
        from pathlib import Path

        tmp = Path(tempfile.gettempdir()) / "contract_review_test_fixtures" / "sample_lease.docx"
        if tmp.exists():
            from contract_review.orchestration import run_pipeline
            result = run_pipeline(str(tmp))
            assert "extraction_results" in result
            assert isinstance(result["extraction_results"], list)
