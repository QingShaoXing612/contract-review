"""知识库检索主入口（Section 6）。

双后端架构：
- Milvus + BGE embedding 语义检索（主路径）
- 内存 bigram 关键词检索（回退路径，Milvus 不可用时自动切换）

接口不变：search() / retrieve()。
"""

from __future__ import annotations

import logging
import re

from ..core.models import Clause
from .exceptions import RetrievalError
from .models import KnowledgeEntry, RetrievalResult
from .taxonomy import get_partition

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# 知识库种子数据（从 seed_data 模块加载，Milvus 不可用时用作回退）
# ═══════════════════════════════════════════════════════════════════════════════

_MOCK_KNOWLEDGE: list[KnowledgeEntry] = []


def _load_seed() -> list[KnowledgeEntry]:
    """从 seed_data 模块加载种子法条。"""
    try:
        from .seed_data import get_seed_entries

        entries = get_seed_entries()
        logger.info("已加载 %d 条种子法条", len(entries))
        return entries
    except ImportError:
        logger.warning("seed_data 模块不可用，使用最小回退数据集")
        return list(_FALLBACK_MOCK)


def _get_mock() -> list[KnowledgeEntry]:
    """懒加载种子数据。"""
    global _MOCK_KNOWLEDGE
    if not _MOCK_KNOWLEDGE:
        _MOCK_KNOWLEDGE = _load_seed()
    return _MOCK_KNOWLEDGE


# ── 以下为保留的原始 16 条 mock（不再使用，仅作参考，所有数据已迁移到 seed_data.py）──
_LEGACY_MOCK: list[KnowledgeEntry] = []  # noqa: F841 — 数据已迁移到 seed_data.py

# 如果 seed_data 加载失败，回退到核心法条
_FALLBACK_MOCK: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="FALLBACK_465", text="依法成立的合同，受法律保护。",
        source="民法典", article_no="第465条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="FALLBACK_509", text="当事人应当按照约定全面履行自己的义务。",
        source="民法典", article_no="第509条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="FALLBACK_577", text="当事人一方不履行合同义务或者履行合同义务不符合约定的，应当承担继续履行、采取补救措施或者赔偿损失等违约责任。",
        source="民法典", article_no="第577条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="FALLBACK_586", text="定金的数额不得超过主合同标的额百分之二十，超过部分不产生定金的效力。",
        source="民法典", article_no="第586条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
]


# ═══════════════════════════════════════════════════════════════════════════════
# Milvus 后端状态（懒初始化）
# ═══════════════════════════════════════════════════════════════════════════════

_milvus_checked: bool = False
_milvus_available: bool = False
_seeded: bool = False


def _check_milvus() -> bool:
    """检测 Milvus 是否可用（只 ping 一次，缓存结果）。"""
    global _milvus_checked, _milvus_available
    if not _milvus_checked:
        try:
            from .milvus_store import get_store
            store = get_store()
            _milvus_available = store.ping()
            if _milvus_available:
                logger.info("Milvus 可用: 192.168.88.100:19530")
            else:
                logger.info("Milvus 不可用，回退到内存关键词检索")
        except Exception as exc:
            logger.debug("Milvus 检测异常: %s", exc)
            _milvus_available = False
        _milvus_checked = True
    return _milvus_available


def _ensure_seeded() -> None:
    """确保 Milvus 中已有种子数据。"""
    global _seeded
    if _seeded:
        return

    try:
        from .milvus_store import get_store

        store = get_store()

        # 创建 Collection（如不存在）
        if not store.collection_exists():
            store.create_collection()

        # 如果 Collection 为空，导入 mock 知识库
        if store.count == 0:
            store.insert(_get_mock())
            logger.info("已导入 %d 条种子知识到 Milvus", len(_get_mock()))
        else:
            logger.info("Milvus 中已有 %d 条知识条目，跳过种子导入", store.count)

        _seeded = True
    except Exception as exc:
        logger.warning("Milvus 种子导入失败，仍使用回退检索: %s", exc)


# ═══════════════════════════════════════════════════════════════════════════════
# 关键词检索（回退路径）
# ═══════════════════════════════════════════════════════════════════════════════


def _keyword_score(query: str, text: str) -> float:
    """基于 bigram 重叠的关键词打分（Jaccard 系数）。"""
    def _bigrams(s: str) -> set[str]:
        chars = re.findall(r"[一-鿿]", s)
        return {chars[i] + chars[i + 1] for i in range(len(chars) - 1)}

    query_grams = _bigrams(query)
    text_grams = _bigrams(text)

    if not query_grams:
        return 0.0

    overlap = query_grams & text_grams
    return len(overlap) / len(query_grams)


def _time_filter(entry: KnowledgeEntry, ref_date: str) -> bool:
    """时点过滤：法条在 ref_date 时有效。"""
    if not ref_date:
        return True
    if entry.effective_date and entry.effective_date > ref_date:
        return False
    if entry.invalid_date and entry.invalid_date < ref_date:
        return False
    return True


def _search_mock(
    query: str,
    *,
    contract_type: str = "",
    clause_category: str = "",
    ref_date: str = "",
    top_k: int = 8,
) -> RetrievalResult:
    """内存 bigram 关键词检索（回退实现）。"""
    if not query:
        return RetrievalResult(query=query, contract_type=contract_type, top_k=top_k)

    partition = get_partition(contract_type) if contract_type else "通用"

    # 双路检索：专属 + 通用
    specific_candidates = [
        e for e in _get_mock()
        if e.contract_type in (partition, "通用")
        and (not clause_category or clause_category in e.clause_category or not e.clause_category)
        and _time_filter(e, ref_date)
    ]
    general_candidates = [
        e for e in _get_mock()
        if e.contract_type == "通用"
        and e not in specific_candidates
        and _time_filter(e, ref_date)
    ]

    all_candidates = specific_candidates + general_candidates
    scored = [(_keyword_score(query, e.text), e) for e in all_candidates]
    scored.sort(key=lambda x: x[0], reverse=True)

    entries = [e for s, e in scored[:top_k] if s > 0]

    return RetrievalResult(
        query=query,
        entries=entries,
        contract_type=contract_type,
        top_k=top_k,
        total_hits=len([s for s, _ in scored if s > 0]),
    )


def _search_milvus(
    query: str,
    *,
    contract_type: str = "",
    clause_category: str = "",
    ref_date: str = "",
    top_k: int = 8,
) -> RetrievalResult:
    """Milvus 语义检索（主路径）。"""
    from .milvus_store import get_store

    store = get_store()
    partition = get_partition(contract_type) if contract_type else ""

    entries = store.search(
        query,
        contract_type=partition,
        clause_category=clause_category,
        ref_date=ref_date,
        top_k=top_k,
    )

    return RetrievalResult(
        query=query,
        entries=entries,
        contract_type=contract_type,
        top_k=top_k,
        total_hits=len(entries),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 公开 API
# ═══════════════════════════════════════════════════════════════════════════════


def search(
    query: str,
    *,
    contract_type: str = "",
    clause_category: str = "",
    ref_date: str = "",
    top_k: int = 8,
) -> RetrievalResult:
    """知识库检索。

    自动选择后端：
    - Milvus 可用 → 语义检索（BGE embedding + 向量相似度）
    - Milvus 不可用 → 内存 bigram 关键词检索（回退）

    Args:
        query: 检索查询文本
        contract_type: 合同类型（用于分区过滤）
        clause_category: 条款类别（用于标量过滤）
        ref_date: 法条时点参考日期（存量旧合同=签订日，待签新合同=当前日）
        top_k: 返回条数

    Returns:
        RetrievalResult 包含匹配的知识条目列表
    """
    if not query:
        return RetrievalResult(query=query, contract_type=contract_type, top_k=top_k)

    # 尝试 Milvus 路径
    if _check_milvus():
        try:
            _ensure_seeded()
            return _search_milvus(
                query,
                contract_type=contract_type,
                clause_category=clause_category,
                ref_date=ref_date,
                top_k=top_k,
            )
        except Exception as exc:
            logger.warning("Milvus 检索异常，回退到内存检索: %s", exc)

    # 回退路径
    return _search_mock(
        query,
        contract_type=contract_type,
        clause_category=clause_category,
        ref_date=ref_date,
        top_k=top_k,
    )


def retrieve(
    clause: Clause,
    *,
    contract_type: str = "",
    ref_date: str = "",
    top_k: int = 8,
) -> RetrievalResult:
    """对单个条款执行知识库检索（Section 6.4 路由流程）。

    Args:
        clause: Section 4 产出的 Clause
        contract_type: Section 2 产出的合同类型
        ref_date: 法条时点参考日期
        top_k: 返回条数

    Returns:
        RetrievalResult
    """
    query_parts = [clause.text[:500]]
    if clause.category.value != "通用":
        query_parts.insert(0, clause.category.value)

    query = " ".join(query_parts)

    try:
        return search(
            query,
            contract_type=contract_type,
            clause_category=clause.category.value if clause.category.value != "通用" else "",
            ref_date=ref_date,
            top_k=top_k,
        )
    except Exception as exc:
        raise RetrievalError(
            detail=f"检索失败: {exc}",
            hint="请检查知识库是否正常加载",
        ) from exc


# ═══════════════════════════════════════════════════════════════════════════════
# 运维接口
# ═══════════════════════════════════════════════════════════════════════════════


def reset_milvus_cache() -> None:
    """重置 Milvus 连接缓存（测试/运维用）。"""
    global _milvus_checked, _milvus_available, _seeded
    _milvus_checked = False
    _milvus_available = False
    _seeded = False
    from .milvus_store import reset_store
    reset_store()
