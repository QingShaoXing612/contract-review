"""LLM 配置——从环境变量读取 DeepSeek API 参数。

环境变量:
    DEEPSEEK_API_KEY  — API 密钥（必填）
    DEEPSEEK_BASE_URL — API 端点（默认 https://api.deepseek.com）
    DEEPSEEK_MODEL    — 模型名称（默认 deepseek-chat）
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class LLMConfig:
    """LLM API 配置，全部来自环境变量。"""

    api_key: str
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    # 调用参数默认值
    max_tokens: int = 2048
    temperature: float = 0.1  # 低温度 → 确定性输出，适合分类/抽取
    request_timeout: float = 60.0  # 单次请求超时秒数

    # 断路器参数
    circuit_failure_threshold: int = 5
    circuit_timeout_seconds: float = 30.0

    # 重试
    max_retries: int = 2


def get_llm_config() -> LLMConfig:
    """从环境变量读取 LLM 配置，缺少 API Key 时抛 RuntimeError。"""
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "缺少 DEEPSEEK_API_KEY 环境变量。请在启动前设置:\n"
            "  export DEEPSEEK_API_KEY=sk-xxx          # Linux/macOS\n"
            "  set DEEPSEEK_API_KEY=sk-xxx             # Windows cmd\n"
            "  $env:DEEPSEEK_API_KEY='sk-xxx'          # PowerShell"
        )

    return LLMConfig(
        api_key=api_key,
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/"),
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        max_tokens=int(os.getenv("DEEPSEEK_MAX_TOKENS", "2048")),
        temperature=float(os.getenv("DEEPSEEK_TEMPERATURE", "0.1")),
        request_timeout=float(os.getenv("DEEPSEEK_TIMEOUT", "60.0")),
    )
