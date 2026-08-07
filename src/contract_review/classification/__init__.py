"""合同分类与元信息抽取（Section 2）。

提供 classify_contract() 统一入口，消费 ImportResult，产出 ContractMeta。
分类策略：正则快速路径（始终执行）→ LLM 兜底（预留接口）。
"""

from .classifier import classify_contract  # noqa: F401
from .exceptions import ClassificationError  # noqa: F401
