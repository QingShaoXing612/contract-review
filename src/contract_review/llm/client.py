"""LLM 客户端——OpenAI SDK 封装 + 断路器保护。

统一入口：
    from contract_review.llm import get_client
    client = get_client()
    result = client.chat_json([...])

单例模式，惰性初始化，所有调用受 CircuitBreaker 保护。
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from openai import OpenAI

from ..errors.circuit_breaker import CircuitBreaker
from .config import LLMConfig, get_llm_config

logger = logging.getLogger(__name__)

# ── 单例 ──────────────────────────────────────────────────────────────────────

_client: LLMClient | None = None


def get_client() -> LLMClient:
    """获取 LLM 客户端单例，惰性初始化。

    首次调用时从环境变量读取配置并创建连接。
    """
    global _client
    if _client is None:
        config = get_llm_config()
        _client = LLMClient(config)
        logger.info(
            "LLM 客户端初始化: model=%s base_url=%s",
            config.model, config.base_url,
        )
    return _client


# ── 客户端 ────────────────────────────────────────────────────────────────────


class LLMClient:
    """DeepSeek API 客户端，兼容 OpenAI 协议。"""

    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self._openai = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.request_timeout,
            max_retries=config.max_retries,
        )
        self._circuit = CircuitBreaker(
            failure_threshold=config.circuit_failure_threshold,
            timeout_seconds=config.circuit_timeout_seconds,
        )

    @property
    def model(self) -> str:
        return self._config.model

    # ── 基础调用 ──────────────────────────────────────────────────────────

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """发送 chat completion 请求，返回文本内容。

        Args:
            messages: OpenAI 格式消息列表 [{"role": "...", "content": "..."}]
            temperature: 默认 0.1（确定性输出）
            max_tokens: 默认 2048

        Returns:
            LLM 回复文本

        Raises:
            RuntimeError: 断路器熔断时
            Exception: API 错误直接透传（调用方负责降级）
        """
        return self._circuit.call(
            self._do_chat,
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
    ) -> dict[str, Any]:
        """发送 chat completion 请求，要求 JSON 格式输出。

        Args:
            messages: 消息列表
            temperature: 默认 0.1

        Returns:
            解析后的 JSON dict

        Raises:
            ValueError: LLM 返回非 JSON 文本
        """
        # 在 system prompt 末尾追加 JSON 格式要求
        if messages and messages[0]["role"] == "system":
            messages = list(messages)  # 不修改调用方传入的列表
            messages[0] = dict(messages[0])
            messages[0]["content"] += "\n\n请只返回 JSON，不要包含任何其他文本。"

        raw = self._circuit.call(
            self._do_chat,
            messages,
            temperature=temperature,
            max_tokens=None,  # JSON 不截断
        )

        return self._parse_json(raw)

    # ── 内部实现 ──────────────────────────────────────────────────────────

    def _do_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """实际 API 调用（无断路器包装）。"""
        temp = temperature if temperature is not None else self._config.temperature
        mt = max_tokens if max_tokens is not None else self._config.max_tokens

        t0 = time.perf_counter()
        response = self._openai.chat.completions.create(
            model=self._config.model,
            messages=messages,
            temperature=temp,
            max_tokens=mt,
        )
        elapsed = time.perf_counter() - t0

        content = response.choices[0].message.content or ""
        usage = response.usage
        tokens_info = ""
        if usage:
            tokens_info = f" prompt={usage.prompt_tokens} completion={usage.completion_tokens}"

        logger.info(
            "LLM 调用完成: model=%s elapsed=%.1fs%s",
            self._config.model, elapsed, tokens_info,
        )
        return content

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        """从 LLM 回复中解析 JSON——容忍 markdown code fence。"""
        text = raw.strip()

        # 去掉可能的 markdown code fence
        if text.startswith("```"):
            # 找到第一个换行后的内容
            idx = text.find("\n")
            if idx != -1:
                text = text[idx + 1:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # 尝试提取第一个 JSON 对象
            brace_start = text.find("{")
            brace_end = text.rfind("}")
            if brace_start != -1 and brace_end > brace_start:
                text = text[brace_start:brace_end + 1]
                return json.loads(text)

            raise ValueError(
                f"LLM 返回内容无法解析为 JSON（前 200 字符）: {raw[:200]}"
            ) from None
