"""合同切块主入口（Section 4）。

将合同全文按编号体系切分为最小完整条款单元。
流程：分块 → 判定主层 → 切分为条款 → 预分类。
"""

from __future__ import annotations

import logging
import re
from typing import Any

from ..core.models import (
    Clause,
    ClauseCategory,
    ContractMeta,
    ImportResult,
    PageSpan,
)
from .exceptions import ChunkingError
from .patterns import (
    CATEGORY_KEYWORDS,
    detect_level,
    marker_to_int,
)

logger = logging.getLogger(__name__)

# 过大条款拆分阈值
SPLIT_CHAR_THRESHOLD = 600
SPLIT_CHILD_COUNT_THRESHOLD = 3
# 过碎合并阈值
MERGE_CHAR_THRESHOLD = 100


def chunk_contract(
    import_result: ImportResult,
    *,
    contract_meta: ContractMeta | None = None,
) -> list[Clause]:
    """将合同全文切分为条款单元列表。

    Args:
        import_result: Section 1 产出的 ImportResult
        contract_meta: Section 2 产出的 ContractMeta（用于预分类上下文）

    Returns:
        Clause 列表，按原文顺序排列

    Raises:
        ChunkingError: 切块过程异常（WARNING 级，不阻塞）
    """
    full_text = import_result.full_text
    page_map = import_result.page_map

    if not full_text or not full_text.strip():
        return []

    try:
        # ── 1. 按行分块，识别编号层级 ──
        blocks = _split_into_blocks(full_text, page_map)

        # ── 2. 动态判定主切分层 ──
        main_level = _determine_main_level(blocks)

        # ── 3. 按主层切分为条款 ──
        clauses = _split_into_clauses(blocks, main_level)

        # ── 4. 条款类别预标注 ──
        contract_type = contract_meta.contract_type if contract_meta else ""
        for clause in clauses:
            category, confidence = _pre_classify(clause.text, contract_type)
            clause.category = category
            clause.category_confidence = confidence

        logger.info(
            "切块完成: %d 条款 | 主层=%d | contract_type=%s",
            len(clauses), main_level, contract_type or "N/A",
        )

        return clauses

    except ChunkingError:
        raise
    except Exception as exc:
        raise ChunkingError(
            detail=f"切块过程异常: {exc}",
            hint="请检查合同文本格式是否规范",
        ) from exc


# ═══════════════════════════════════════════════════════════════════════════════
# 第一步：按行分块
# ═══════════════════════════════════════════════════════════════════════════════


def _split_into_blocks(
    text: str,
    page_map: list[PageSpan],
) -> list[dict[str, Any]]:
    """将文本按行分割为带编号信息的 block 列表。

    每个 block 包含：text, level, marker, char_start, char_end, page
    """
    blocks: list[dict[str, Any]] = []
    pos = 0
    lines = text.split("\n")

    for line in lines:
        # 跳过空行但保留位置偏移（\n 占 1 字符）
        line_start = pos
        line_end = pos + len(line)
        pos = line_end + 1  # +1 for \n

        if not line.strip():
            continue

        level, marker = detect_level(line)
        page = _char_to_page(line_start, page_map)

        blocks.append({
            "text": line,
            "level": level,
            "marker": marker,
            "char_start": line_start,
            "char_end": line_end,
            "page": page,
        })

    return blocks


def _char_to_page(char_pos: int, page_map: list[PageSpan]) -> int:
    """将字符偏移映射到页码。"""
    for ps in page_map:
        if ps.char_start <= char_pos < ps.char_end:
            return ps.page
    # 落在最后一页之后 → 最后一页
    if page_map and char_pos >= page_map[-1].char_end:
        return page_map[-1].page
    return 1


# ═══════════════════════════════════════════════════════════════════════════════
# 第二步：动态判定主切分层
# ═══════════════════════════════════════════════════════════════════════════════


def _determine_main_level(blocks: list[dict[str, Any]]) -> int:
    """扫描全文统计各级编号出现次数和连续性，选出最佳主切分层。

    量化公式：score = count × 0.6 + continuity × 0.4
    默认 fallback：level 1（条级）
    """
    level_stats: dict[int, dict] = {
        lv: {"count": 0, "markers": []} for lv in range(5)
    }

    for b in blocks:
        if b["level"] is not None and b["marker"]:
            lv = b["level"]
            level_stats[lv]["count"] += 1
            level_stats[lv]["markers"].append(b["marker"])

    best_level, best_score = 1, 0  # 默认 level 1（条级）

    for lv, stats in level_stats.items():
        if stats["count"] < 2:
            continue
        continuity = _compute_continuity(stats["markers"])
        score = stats["count"] * 0.6 + continuity * 0.4
        if score > best_score:
            best_score = score
            best_level = lv

    return best_level


def _compute_continuity(markers: list[str]) -> float:
    """计算编号序列的连续性得分 (0~1)。"""
    if len(markers) < 2:
        return 1.0

    nums = [marker_to_int(m) for m in markers]
    nums = [n for n in nums if n is not None]
    if len(nums) < 2:
        return 0.5

    expected = list(range(min(nums), max(nums) + 1))
    hit = sum(1 for n in expected if n in nums)
    return hit / len(expected)


# ═══════════════════════════════════════════════════════════════════════════════
# 第三步：按主层切分为条款
# ═══════════════════════════════════════════════════════════════════════════════


def _split_into_clauses(
    blocks: list[dict[str, Any]],
    main_level: int,
) -> list[Clause]:
    """以主层编号为边界，将子级内容和正文归并到条款单元。"""
    clauses: list[Clause] = []
    current: dict[str, Any] | None = None
    clause_counter = 0

    for b in blocks:
        level = b["level"]
        marker = b["marker"]

        # 命中主层或更粗层 → 开新条款
        if level is not None and level <= main_level:
            if current:
                _finalize_current(current, clauses, clause_counter)
                clause_counter += 1

            current = {
                "clause_no": marker,
                "title": b["text"].strip(),
                "text": b["text"],
                "char_start": b["char_start"],
                "char_end": b["char_end"],
                "page_start": b["page"],
                "page_end": b["page"],
                "level": level,
                "children_markers": [],
            }
        else:
            # 子级/正文 → 并入当前条款
            if current is None:
                # 首部无编号内容
                current = {
                    "clause_no": "PREAMBLE",
                    "title": "首部",
                    "text": "",
                    "char_start": b["char_start"],
                    "char_end": b["char_end"],
                    "page_start": b["page"],
                    "page_end": b["page"],
                    "level": -1,
                    "children_markers": [],
                }
            if current["text"]:
                current["text"] += "\n"
            current["text"] += b["text"]
            current["char_end"] = b["char_end"]
            current["page_end"] = b["page"]
            if marker:
                current["children_markers"].append(marker)

    # 收尾最后一条
    if current:
        _finalize_current(current, clauses, clause_counter)

    return clauses


def _finalize_current(
    cur: dict[str, Any],
    clauses: list[Clause],
    index: int,
) -> None:
    """将当前条款字典转为 Clause 对象并添加到列表。"""
    # 构造 clause_id
    clause_no = cur["clause_no"]
    if clause_no == "PREAMBLE":
        clause_id = "PREAMBLE"
    else:
        clause_id = str(index + 1)

    # 生成 title
    title = cur.get("title", "")
    if not title:
        # 取全文第一行作为标题
        title = cur["text"].split("\n")[0].strip()[:80]

    # 判断 type（简易判断：含表格标记 → table，首部 → preamble）
    clause_type = "clause"
    if clause_id == "PREAMBLE":
        clause_type = "preamble"
    elif "|" in cur["text"] and "---" in cur["text"]:
        clause_type = "table"

    clause = Clause(
        clause_id=clause_id,
        parent_id=None,
        parent_title=None,
        level=cur["level"],
        title=title,
        text=cur["text"],
        type=clause_type,
        category=ClauseCategory.GENERAL,
        category_confidence=0.0,
        page=(cur["page_start"], cur["page_end"]),
        char_span=(cur["char_start"], cur["char_end"]),
        confidence=1.0,
        need_human_review=False,
    )

    clauses.append(clause)


# ═══════════════════════════════════════════════════════════════════════════════
# 第四步：条款类别预标注
# ═══════════════════════════════════════════════════════════════════════════════


def pre_classify_clause_category(
    clause_text: str,
    contract_type: str = "",
) -> tuple[ClauseCategory, float]:
    """基于条款文本关键词快速预分类。

    不要求 100% 准确，供后续检索阶段缩小范围。
    """
    text_head = clause_text[:200]
    scores: dict[str, int] = {}
    max_score = 0
    best_category = "通用"

    for cat, kws in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in kws if kw in text_head)
        scores[cat] = score
        if score > max_score:
            max_score = score
            best_category = cat

    if max_score == 0:
        return ClauseCategory.GENERAL, 0.5

    # 置信度：1 个关键词命中 → 0.6，≥3 个 → 0.85，其余线性插值
    confidence = 0.6 + min(max_score, 3) / 3 * 0.25  # max 0.85
    if confidence > 0.85:
        confidence = 0.85

    return ClauseCategory(best_category), round(confidence, 4)


# 内部使用
_pre_classify = pre_classify_clause_category
