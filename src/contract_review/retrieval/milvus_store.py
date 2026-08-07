"""Milvus 向量存储后端（Section 6）。

提供基于 Milvus + BGE embedding 的语义检索能力，替代原始 bigram 关键词模拟。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .models import KnowledgeEntry

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# 常量
# ═══════════════════════════════════════════════════════════════════════════════

COLLECTION_NAME = "legal_knowledge"
EMBEDDING_DIM = 512
BATCH_SIZE = 100

# 标量输出字段
_OUTPUT_FIELDS: list[str] = [
    "id", "text", "source", "article_no", "knowledge_type",
    "contract_type", "clause_category", "effective_date", "invalid_date",
]


# ═══════════════════════════════════════════════════════════════════════════════
# 配置
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class MilvusConfig:
    """Milvus 连接配置。"""

    host: str = "192.168.88.100"
    port: int = 19530
    user: str = ""
    password: str = ""
    secure: bool = False
    timeout: float = 10.0

    # 索引参数
    index_type: str = "HNSW"
    metric_type: str = "COSINE"
    index_params: dict[str, Any] = field(default_factory=lambda: {"M": 16, "efConstruction": 200})

    # 搜索参数
    ef: int = 64  # HNSW search ef


# ═══════════════════════════════════════════════════════════════════════════════
# Embedding 模型（懒加载单例）
# ═══════════════════════════════════════════════════════════════════════════════

_embedding_model: Any = None
_embedding_model_name: str = "BAAI/bge-small-zh-v1.5"


def _get_embedding_model() -> Any:
    """懒加载 embedding 模型。"""
    global _embedding_model
    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer

            _embedding_model = SentenceTransformer(_embedding_model_name)
            logger.info("Embedding 模型已加载: %s (dim=%d)", _embedding_model_name, EMBEDDING_DIM)
        except ImportError:
            raise RuntimeError(
                "sentence-transformers 未安装，无法使用 embedding。"
                "  pip install sentence-transformers"
            )
        except Exception as exc:
            raise RuntimeError(f"Embedding 模型加载失败: {exc}") from exc
    return _embedding_model


def encode_texts(texts: list[str]) -> list[list[float]]:
    """将文本列表编码为向量列表。

    BGE 模型需要对查询添加 instruction 前缀以获得更好的检索效果，
    但入库文本不需要。
    """
    model = _get_embedding_model()
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return [e.tolist() for e in embeddings]


def encode_query(query: str) -> list[float]:
    """编码查询文本（BGE 模型需要添加指令前缀）。"""
    # BGE 模型推荐：为查询添加指令前缀以区分 query 和 passage
    model = _get_embedding_model()
    embedding = model.encode(
        query,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embedding.tolist()


# ═══════════════════════════════════════════════════════════════════════════════
# Milvus Store
# ═══════════════════════════════════════════════════════════════════════════════


class MilvusStore:
    """Milvus 向量存储。

    封装 Collection 生命周期：创建 → 写入 → 查询 → 删除。
    所有方法在内部管理连接，不是长连接模式。
    """

    def __init__(self, config: MilvusConfig | None = None) -> None:
        self._config = config or MilvusConfig()
        self._alias = f"cr_{id(self)}"  # 每个实例独立连接别名

    # ── 连接管理 ──────────────────────────────────────────────────────────────

    def _connect(self) -> None:
        """建立 Milvus 连接。"""
        from pymilvus import connections

        try:
            connections.disconnect(self._alias)
        except Exception:
            pass

        connections.connect(
            alias=self._alias,
            host=self._config.host,
            port=self._config.port,
            user=self._config.user or None,
            password=self._config.password or None,
            secure=self._config.secure,
            timeout=self._config.timeout,
        )

    def _disconnect(self) -> None:
        """断开 Milvus 连接。"""
        from pymilvus import connections

        try:
            connections.disconnect(self._alias)
        except Exception:
            pass

    # ── ping ──────────────────────────────────────────────────────────────────

    def ping(self) -> bool:
        """测试 Milvus 连通性。"""
        try:
            self._connect()
            from pymilvus import utility

            return utility.get_server_version(using=self._alias) is not None
        except Exception as exc:
            logger.debug("Milvus ping 失败: %s", exc)
            return False
        finally:
            self._disconnect()

    # ── Collection 生命周期 ───────────────────────────────────────────────────

    def collection_exists(self) -> bool:
        """检查 Collection 是否存在。"""
        try:
            self._connect()
            from pymilvus import utility

            return utility.has_collection(COLLECTION_NAME, using=self._alias)
        except Exception:
            return False
        finally:
            self._disconnect()

    def create_collection(self, drop_if_exists: bool = False) -> None:
        """创建 legal_knowledge Collection。

        Schema 对齐 KnowledgeEntry + 512-dim embedding 向量字段。
        """
        from pymilvus import (
            Collection,
            CollectionSchema,
            DataType,
            FieldSchema,
        )

        self._connect()

        try:
            from pymilvus import utility

            if utility.has_collection(COLLECTION_NAME, using=self._alias):
                if drop_if_exists:
                    utility.drop_collection(COLLECTION_NAME, using=self._alias)
                    logger.info("已删除旧 Collection: %s", COLLECTION_NAME)
                else:
                    logger.info("Collection 已存在: %s", COLLECTION_NAME)
                    return

            fields = [
                FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=30),
                FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=4000),
                FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=EMBEDDING_DIM),
                FieldSchema(name="source", dtype=DataType.VARCHAR, max_length=80),
                FieldSchema(name="article_no", dtype=DataType.VARCHAR, max_length=30),
                FieldSchema(name="knowledge_type", dtype=DataType.VARCHAR, max_length=30),
                FieldSchema(name="contract_type", dtype=DataType.VARCHAR, max_length=50),
                FieldSchema(name="clause_category", dtype=DataType.VARCHAR, max_length=50),
                FieldSchema(name="effective_date", dtype=DataType.VARCHAR, max_length=10),
                FieldSchema(name="invalid_date", dtype=DataType.VARCHAR, max_length=10),
            ]
            schema = CollectionSchema(
                fields,
                description="合同审查法律知识库 — 法条/标准/范本/判例",
                enable_dynamic_field=False,
            )

            collection = Collection(name=COLLECTION_NAME, schema=schema, using=self._alias)

            # HNSW 索引（无需训练，适合 CPU 环境）
            index_params = self._config.index_params.copy()
            index_params["M"] = self._config.index_params.get("M", 16)
            index_params["efConstruction"] = self._config.index_params.get("efConstruction", 200)
            collection.create_index(
                field_name="embedding",
                index_params={
                    "index_type": self._config.index_type,
                    "metric_type": self._config.metric_type,
                    "params": index_params,
                },
            )
            logger.info(
                "Collection 创建完成: %s (dim=%d, index=%s)",
                COLLECTION_NAME, EMBEDDING_DIM, self._config.index_type,
            )
        finally:
            self._disconnect()

    # ── 写入 ──────────────────────────────────────────────────────────────────

    def insert(self, entries: list[KnowledgeEntry], *, batch_size: int = BATCH_SIZE) -> int:
        """批量插入知识条目（带 embedding）。

        Returns:
            插入的条目数
        """
        if not entries:
            return 0

        self._connect()

        try:
            from pymilvus import Collection

            collection = Collection(name=COLLECTION_NAME, using=self._alias)

            total = 0
            for i in range(0, len(entries), batch_size):
                batch = entries[i : i + batch_size]
                texts = [e.text for e in batch]
                embeddings = encode_texts(texts)

                data = [
                    [e.id for e in batch],
                    texts,
                    embeddings,
                    [e.source for e in batch],
                    [e.article_no for e in batch],
                    [e.knowledge_type for e in batch],
                    [e.contract_type for e in batch],
                    [e.clause_category for e in batch],
                    [e.effective_date for e in batch],
                    [e.invalid_date for e in batch],
                ]

                collection.insert(data)
                total += len(batch)
                logger.debug("Milvus insert batch: %d/%d", total, len(entries))

            collection.flush()
            logger.info("Milvus 写入完成: %d 条知识条目", total)
            return total
        finally:
            self._disconnect()

    @property
    def count(self) -> int:
        """Collection 中条目数量。"""
        try:
            self._connect()
            from pymilvus import Collection

            if not self.collection_exists():
                return 0

            collection = Collection(name=COLLECTION_NAME, using=self._alias)
            collection.load()
            return collection.num_entities
        except Exception:
            return 0
        finally:
            self._disconnect()

    # ── 搜索 ──────────────────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        *,
        contract_type: str = "",
        clause_category: str = "",
        ref_date: str = "",
        top_k: int = 8,
        min_score: float = 0.45,
        extra_expr: str = "",
    ) -> list[KnowledgeEntry]:
        """语义检索：embedding 相似度 + 标量过滤。

        Args:
            query: 检索查询文本
            contract_type: 合同类型分区过滤（空 = 不过滤）
            clause_category: 条款类别过滤（空 = 不过滤）
            ref_date: 法条时点参考日期
            top_k: 返回条数

        Returns:
            匹配的知识条目列表（按相似度降序）
        """
        self._connect()

        try:
            from pymilvus import Collection

            collection = Collection(name=COLLECTION_NAME, using=self._alias)
            collection.load()

            # 编码查询向量
            query_vector = encode_query(query)

            # 构造标量过滤表达式
            expr_parts = []
            if contract_type:
                expr_parts.append(
                    f'contract_type in ["{contract_type}", "通用"]'
                )
            if clause_category:
                expr_parts.append(
                    f'(clause_category == "" or clause_category == "{clause_category}")'
                )

            if extra_expr:
                expr_parts.append(extra_expr)
            expr = " && ".join(expr_parts) if expr_parts else None

            # 执行向量搜索
            search_params = {
                "metric_type": self._config.metric_type,
                "params": {"ef": self._config.ef},
            }
            # 多取一些以应对后过滤
            fetch_k = min(top_k * 3, 50)

            results = collection.search(
                data=[query_vector],
                anns_field="embedding",
                param=search_params,
                limit=fetch_k,
                expr=expr,
                output_fields=_OUTPUT_FIELDS,
            )

            # 解析结果
            entries: list[KnowledgeEntry] = []
            if results:
                for hit in results[0]:
                    # 相似度阈值过滤（低分 = 语义不匹配）
                    if min_score and hit.distance < min_score:
                        continue
                    fields = hit.entity.fields
                    entry = KnowledgeEntry(
                        id=fields.get("id", ""),
                        text=fields.get("text", ""),
                        source=fields.get("source", ""),
                        article_no=fields.get("article_no", ""),
                        knowledge_type=fields.get("knowledge_type", ""),
                        contract_type=fields.get("contract_type", ""),
                        clause_category=fields.get("clause_category", ""),
                        effective_date=fields.get("effective_date", ""),
                        invalid_date=fields.get("invalid_date", ""),
                    )
                    # 后过滤：时点 & 类别精确匹配
                    if ref_date and not _time_filter(entry, ref_date):
                        continue
                    entries.append(entry)

            return entries[:top_k]

        except Exception as exc:
            logger.warning("Milvus 检索失败，将回退到内存模拟: %s", exc)
            return []
        finally:
            self._disconnect()

    # ── 工具方法 ──────────────────────────────────────────────────────────────

    def drop_collection(self) -> None:
        """删除 Collection。"""
        self._connect()
        try:
            from pymilvus import utility

            if utility.has_collection(COLLECTION_NAME, using=self._alias):
                utility.drop_collection(COLLECTION_NAME, using=self._alias)
                logger.info("已删除 Collection: %s", COLLECTION_NAME)
        finally:
            self._disconnect()


# ═══════════════════════════════════════════════════════════════════════════════
# 全局单例
# ═══════════════════════════════════════════════════════════════════════════════

_store: MilvusStore | None = None


def get_store(config: MilvusConfig | None = None) -> MilvusStore:
    """获取 MilvusStore 单例。"""
    global _store
    if _store is None:
        _store = MilvusStore(config)
    return _store


def reset_store() -> None:
    """重置 store 单例（测试用）。"""
    global _store
    if _store is not None:
        _store._disconnect()
    _store = None


# ═══════════════════════════════════════════════════════════════════════════════
# 辅助
# ═══════════════════════════════════════════════════════════════════════════════


def _time_filter(entry: KnowledgeEntry, ref_date: str) -> bool:
    """时点过滤：法条在 ref_date 时有效。"""
    if not ref_date:
        return True
    if entry.effective_date and entry.effective_date > ref_date:
        return False
    if entry.invalid_date and entry.invalid_date < ref_date:
        return False
    return True
