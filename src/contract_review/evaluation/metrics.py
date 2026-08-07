"""评测指标计算（Section 11）。"""

from __future__ import annotations
import logging

logger = logging.getLogger(__name__)


def evaluate(
    predicted_findings: list,
    ground_truth: list,
) -> dict:
    """计算审查结果的准确率和召回率。

    Args:
        predicted_findings: 系统发现的审查问题列表
        ground_truth: 人工标注的问题列表

    Returns:
        {precision, recall, f1, total_predicted, total_actual, matched}
    """
    predicted_ids = {f.clause_id + ":" + getattr(f, 'checkpoint', '') for f in predicted_findings}
    actual_ids = {g.clause_id + ":" + getattr(g, 'checkpoint', '') for g in ground_truth}

    matched = predicted_ids & actual_ids
    precision = len(matched) / len(predicted_ids) if predicted_ids else 0.0
    recall = len(matched) / len(actual_ids) if actual_ids else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    logger.info("评测: P=%.2f R=%.2f F1=%.2f matched=%d", precision, recall, f1, len(matched))

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "total_predicted": len(predicted_ids),
        "total_actual": len(actual_ids),
        "matched": len(matched),
    }
