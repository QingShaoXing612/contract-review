"""学习闭环（Section 10）。收集用户反馈，用于规则优化和模型迭代。MVP 为占位。"""

from __future__ import annotations
import logging

logger = logging.getLogger(__name__)


def record_feedback(
    clause_id: str,
    checkpoint: str,
    user_action: str,  # "采纳" / "忽略" / "修正"
    user_comment: str = "",
) -> dict:
    """记录用户对审查建议的反馈。后续用于优化规则和 fine-tune 模型。"""
    logger.info("反馈记录: clause=%s action=%s comment=%s", clause_id, user_action, user_comment[:50])
    return {"clause_id": clause_id, "action": user_action, "recorded": True}
