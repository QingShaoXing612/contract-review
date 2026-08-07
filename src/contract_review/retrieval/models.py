"""知识条目数据模型（Section 6）。

模拟 Milvus collection schema，核心字段对齐 v3 6.2 设计。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class KnowledgeEntry(BaseModel):
    """知识库条目——法条/标准/范本/判例。"""

    id: str = ""
    text: str = ""
    source: str = ""  # 法律来源 e.g. "民法典" "劳动合同法"
    article_no: str = ""  # 法条编号 e.g. "第703条"
    knowledge_type: str = "law"  # law / standard / template / case
    contract_type: str = ""  # 关联合同类型（partition key）
    clause_category: str = ""  # 关联条款类别
    effective_date: str = ""  # 生效日期
    invalid_date: str = ""  # 失效日期（空=仍有效）


class RetrievalResult(BaseModel):
    """检索结果。"""

    query: str = ""
    entries: list[KnowledgeEntry] = Field(default_factory=list)
    contract_type: str = ""
    top_k: int = 8
    total_hits: int = 0
