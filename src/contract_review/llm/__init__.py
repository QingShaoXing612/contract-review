"""LLM 模块——DeepSeek API 客户端（OpenAI 兼容协议）。

统一入口:
    from contract_review.llm import get_client
    client = get_client()
    result = client.chat_json([...])

环境变量:
    DEEPSEEK_API_KEY  — API 密钥（必填）
    DEEPSEEK_BASE_URL — 默认 https://api.deepseek.com
    DEEPSEEK_MODEL    — 默认 deepseek-chat
"""

from .client import LLMClient, get_client  # noqa: F401
from .config import LLMConfig, get_llm_config  # noqa: F401
