"""条款解析主入口（Section 5）。

对每个条款执行结构化信息抽取（LLM 驱动），并运行跨条款交叉验证。
"""

from __future__ import annotations

import logging

from ..core.models import Clause, ContractMeta, Stance, ValidationResult
from .cross_validator import cross_validate
from .exceptions import ParsingError

logger = logging.getLogger(__name__)

# 每批最多处理的条款数
_BATCH_SIZE = 5


def parse_clauses(
    clauses: list[Clause],
    *,
    contract_meta: ContractMeta | None = None,
    use_llm: bool = False,
) -> list[dict]:
    """对条款列表执行结构化抽取。

    当 use_llm=True 时，调用 LLM 做 few-shot 抽取；
    否则返回空列表（确定性模式）。

    Args:
        clauses: Section 4 产出的 Clause 列表
        contract_meta: Section 2 产出的 ContractMeta
        use_llm: 是否启用 LLM 抽取

    Returns:
        抽取结果列表，每个 dict 包含 clause_id, category, obligations, amounts 等字段
    """
    if not clauses:
        return []

    if not use_llm:
        logger.info("LLM 抽取未启用（use_llm=False），跳过 %d 条条款", len(clauses))
        return []

    contract_type = contract_meta.contract_type if contract_meta else ""
    stance = "中立"
    if contract_meta and hasattr(contract_meta, 'parties'):
        # stance 通过 DocumentMeta 传入；此处用 contract_type 推断上下文
        pass

    results: list[dict] = []

    # 批量处理
    substantive = [c for c in clauses if c.clause_id != "PREAMBLE"]
    for batch_start in range(0, len(substantive), _BATCH_SIZE):
        batch = substantive[batch_start:batch_start + _BATCH_SIZE]
        try:
            batch_results = _llm_extract_batch(batch, contract_type)
            results.extend(batch_results)
        except Exception:
            logger.exception(
                "LLM 抽取失败（条款 %s），跳过本批 %d 条",
                batch[0].clause_id if batch else "?", len(batch),
            )

    logger.info(
        "LLM 抽取完成: %d/%d 条条款成功抽取",
        len(results), len(substantive),
    )
    return results


def _llm_extract_batch(
    clauses: list[Clause],
    contract_type: str,
) -> list[dict]:
    """对一批条款调用 LLM 做结构化抽取。"""
    from ..llm import get_client

    # 构造条款列表文本
    clauses_text_parts = []
    for c in clauses:
        clauses_text_parts.append(f"[ID: {c.clause_id}] {c.title}\n{c.text[:500]}")
    clauses_text = "\n\n".join(clauses_text_parts)

    system_prompt = (
        "你是一位专业的合同审查律师。请对以下合同条款进行结构化信息抽取。\n\n"
        f"合同类型：{contract_type or '未知'}\n\n"
        "对于每个条款，请提取以下信息并以 JSON 数组返回：\n"
        "  - clause_id: 条款编号\n"
        "  - category: 条款类别（违约责任/付款与结算/交付与验收/保密/知识产权/"
        "争议解决/期限与终止/定义/通用）\n"
        "  - obligations: 各方义务列表（空数组表示无明确义务）\n"
        "  - amounts: 金额信息列表，每项含 {description, value, currency}\n"
        "  - deadlines: 时间节点列表\n"
        "  - risks: 潜在风险点列表（空数组表示无明显风险）\n"
        "  - confidence: 抽取置信度（0.0-1.0）\n\n"
        "请只返回 JSON 数组，不要包含任何其他文本。"
    )

    user_prompt = f"请分析以下合同条款：\n\n{clauses_text}"

    client = get_client()
    raw_list = client.chat_json([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ])

    # 校验和规范化
    results: list[dict] = []
    if isinstance(raw_list, list):
        for item in raw_list:
            if isinstance(item, dict) and "clause_id" in item:
                results.append({
                    "clause_id": str(item.get("clause_id", "")),
                    "category": str(item.get("category", "通用")),
                    "obligations": list(item.get("obligations", [])),
                    "amounts": list(item.get("amounts", [])),
                    "deadlines": list(item.get("deadlines", [])),
                    "risks": list(item.get("risks", [])),
                    "confidence": float(item.get("confidence", 0.5)),
                })

    return results


def validate_clauses(
    clauses: list[Clause],
    *,
    contract_meta: ContractMeta | None = None,
) -> list[ValidationResult]:
    """对条款列表执行交叉验证。

    基于确定性规则引擎做跨条款计算验证，不依赖 LLM。

    Args:
        clauses: Section 4 产出的 Clause 列表
        contract_meta: Section 2 产出的 ContractMeta

    Returns:
        ValidationResult 列表
    """
    if not clauses:
        return []

    contract_type = contract_meta.contract_type if contract_meta else ""
    if not contract_type or contract_type == "通用合同":
        logger.info("合同类型未知或通用，跳过交叉验证")
        return []

    try:
        results = cross_validate(clauses, contract_type)
    except Exception as exc:
        raise ParsingError(
            detail=f"交叉验证异常: {exc}",
            hint="请检查合同文本和条款切分是否正确",
        ) from exc

    logger.info(
        "交叉验证完成: %d 条问题 | contract_type=%s",
        len(results), contract_type,
    )

    return results
