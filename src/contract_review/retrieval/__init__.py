"""知识库与检索（Section 6）。

双后端架构：Milvus + BGE embedding 语义检索（主路径）/ 内存 bigram 关键词检索（回退）。
接口不变：search() / retrieve()。
"""

from .exceptions import RetrievalError  # noqa: F401
from .milvus_store import MilvusStore, get_store, reset_store  # noqa: F401
from .models import KnowledgeEntry, RetrievalResult  # noqa: F401
from .retriever import reset_milvus_cache, retrieve, search  # noqa: F401
from .taxonomy import get_partition  # noqa: F401
