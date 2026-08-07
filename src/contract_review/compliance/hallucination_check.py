"""防幻觉校验（Section 7.4）。

对 LLM 审查发现中的法条引用进行真实性验证：
1. 提取每个 finding 的 law_refs（法条编号 + 来源）
2. 查询 Milvus 知识库确认引用是否真实存在
3. 标记无法验证的引用 → hallucination_detected=True
"""

from __future__ import annotations

import logging
from typing import Any

from ..core.models import ReviewFinding

logger = logging.getLogger(__name__)


def check_hallucination(
    findings: list[ReviewFinding],
) -> list[ReviewFinding]:
    """对 LLM 审查发现进行防幻觉校验。

    对每条 finding 的 law_refs，查询 Milvus 知识库验证法条是否存在。
    如果任一引用无法验证且没有合理的不确定标记，标 hallucination_detected。

    Args:
        findings: LLM 审查产生的 ReviewFinding 列表

    Returns:
        同列表（原地修改），每条 finding 的置信度已根据验证结果调整
    """
    if not findings:
        return findings

    # 收集所有需要验证的法条引用
    refs_to_check: list[tuple[int, str, str]] = []  # (finding_idx, article_no, source)
    for i, f in enumerate(findings):
        for ref in f.law_refs:
            if ref.article_no and ref.source:
                refs_to_check.append((i, ref.article_no, ref.source))

    if not refs_to_check:
        logger.info("LLM 发现中无法条引用，跳过防幻觉校验")
        return findings

    # 查询 Milvus
    verified, unverified = _verify_refs(refs_to_check)

    # 更新 finding 置信度
    for i, f in enumerate(findings):
        if not f.law_refs:
            continue

        all_verified = True
        for ref in f.law_refs:
            key = (ref.article_no, ref.source)
            if ref.article_no and ref.source and key not in verified:
                all_verified = False
                logger.warning(
                    "防幻觉: 法条引用未验证 — %s %s (finding: %s)",
                    ref.source, ref.article_no, f.checkpoint[:60],
                )

        if not all_verified:
            # 降低置信度，强制人工复核
            f.confidence = min(f.confidence, 0.4)
            f.need_human_review = True
            if f.reason:
                f.reason += " [⚠ 部分法条引用未通过知识库验证]"
        else:
            # 全部验证通过，提升置信度
            f.confidence = min(f.confidence + 0.1, 0.9)

    unverified_count = len(unverified)
    if unverified_count > 0:
        logger.warning(
            "防幻觉校验: %d/%d 条法条引用未验证",
            unverified_count, len(refs_to_check),
        )

    return findings


def _normalize_article_no(article_no: str) -> str:
    """将中文数字法条编号转换为阿拉伯数字格式。

    "第七百零五条" → "第705条"
    "第585条第1款" → "第585条"
    """
    import re as _re

    # 提取"第X条"部分的X并转换
    def _cn_to_int(s: str) -> int:
        cn = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
              "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
        result = 0
        remaining = s
        if "千" in remaining:
            parts = remaining.split("千", 1)
            result += cn.get(parts[0], 1) * 1000
            remaining = parts[1] if len(parts) > 1 else ""
        if "百" in remaining:
            parts = remaining.split("百", 1)
            result += cn.get(parts[0], 1) * 100
            remaining = parts[1] if len(parts) > 1 else ""
        if "十" in remaining:
            parts = remaining.split("十", 1)
            tens = cn.get(parts[0], 1) if parts[0] else 1
            result += tens * 10
            remaining = parts[1] if len(parts) > 1 else ""
            if remaining:
                remaining = remaining.lstrip("零")
                if remaining:
                    result += cn.get(remaining, 0)
        elif remaining:
            remaining = remaining.lstrip("零")
            if remaining:
                result += cn.get(remaining, 0)
        return result

    m = _re.match(r"第(.+?)条", article_no)
    if m:
        num_part = m.group(1)
        if num_part.isdigit():
            return f"第{num_part}条"
        try:
            return f"第{_cn_to_int(num_part)}条"
        except (KeyError, ValueError):
            return article_no
    return article_no


def _verify_refs(
    refs: list[tuple[int, str, str]],
) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """批量验证法条引用。

    Returns:
        (verified_set, unverified_set) — 每个元素为 (article_no, source)
    """
    verified: set[tuple[str, str]] = set()
    unverified: set[tuple[str, str]] = set()

    try:
        from ..retrieval.milvus_store import get_store

        store = get_store()
        if not store.ping():
            logger.warning("Milvus 不可用，跳过防幻觉校验")
            return verified, unverified

        # 对每条引用执行检索
        seen: set[tuple[str, str]] = set()
        for _, article_no, source in refs:
            normalized_no = _normalize_article_no(article_no)
            key = (article_no, source)
            if key in seen:
                continue
            seen.add(key)

            query = f"{source} {normalized_no}"
            try:
                # 用标量精确匹配验证法条编号（不要语义检索——法条编号是精确标识符）
                results = store.search(
                    query,
                    top_k=1,
                    min_score=0.0,
                    extra_expr=f'article_no == "{normalized_no}"',
                )
                match = any(
                    source in r.source
                    for r in results
                )
                if match:
                    verified.add(key)
                else:
                    unverified.add(key)
            except Exception as exc:
                logger.debug("防幻觉查询失败 [%s %s]: %s", source, article_no, exc)
                unverified.add(key)

        return verified, unverified

    except ImportError:
        logger.warning("Milvus 模块不可用，跳过防幻觉校验")
        return verified, unverified
    except Exception as exc:
        logger.warning("防幻觉校验异常: %s", exc)
        return verified, unverified


def has_hallucination(findings: list[ReviewFinding]) -> bool:
    """检查 findings 列表中是否存在未验证的法条引用。

    供 should_force_human_review() 调用。
    """
    if not findings:
        return False

    for f in findings:
        if f.confidence < 0.5 and f.law_refs:
            # 低置信度 + 有法条引用 = 可能存在幻觉
            # 更精确的判断已经在 check_hallucination() 中完成
            return True

    return False
