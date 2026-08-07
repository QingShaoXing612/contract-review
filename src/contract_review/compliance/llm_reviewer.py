"""LLM 合规审查（Section 7.3）。

将合同条款发送给 DeepSeek，由 LLM 从法律角度找出确定性规则覆盖不到的风险。
输出结构化 ReviewFinding 列表，字段对齐规则引擎输出以便后续双轨对比。

使用 chat_json() 确保输出格式可靠，断路器保护已内建在 LLMClient 中。
"""

from __future__ import annotations

import logging
from typing import Any

from ..core.models import Clause, ContractMeta, LegalReference, ReviewFinding, RiskLevel, Stance

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# System Prompt
# ═══════════════════════════════════════════════════════════════════════════════

_SYSTEM_PROMPT = """你是一位资深合同审查律师，精通中国民法典、公司法、劳动合同法及相关司法解释。

你的任务：审查以下合同条款，识别其中可能存在的法律风险。

审查原则：
1. 从甲方（{stance_party}）的立场审查
2. 只报告有实际风险的问题，不报告合规项
3. 每个风险必须引用具体的法律依据（法条编号 + 来源法律名称）
4. 如果条款没有明显风险，skip 它——不要为了凑数编造问题
5. 引用的法条必须是你确信存在且内容准确的，不要编造法条编号

风险等级定义：
- "致命"：违反法律强制性规定，可能导致合同条款无效
- "高风险"：明显对{stance_party}不利，可能导致重大经济损失
- "提示"：存在潜在风险或可优化空间

返回格式（严格 JSON）：
{{
  "findings": [
    {{
      "clause_id": "条款编号",
      "checkpoint": "审查清单项名称（简短的）",
      "risk_level": "致命 | 高风险 | 提示",
      "reason": "详细的风险说明，引用具体法条内容",
      "law_refs": [
        {{"article_no": "第X条", "source": "民法典"}}
      ],
      "suggestion": "具体的修改建议或替代方案"
    }}
  ]
}}

注意：
- 不要返回任何 JSON 以外的文本
- findings 可以为空数组 [] 如果没有发现风险
- 每个 law_ref 的 article_no 格式为"第X条"或"第X条第Y款"
- source 使用法律的标准简称：民法典、劳动合同法、公司法、担保制度解释 等"""


# ═══════════════════════════════════════════════════════════════════════════════
# Clause formatting
# ═══════════════════════════════════════════════════════════════════════════════


def _format_clauses(clauses: list[Clause], max_clauses: int = 15) -> str:
    """将条款列表格式化为 LLM 可读文本。

    优先发送核心条款（非 PREAMBLE），超出 max_clauses 时按类别多样性采样。
    """
    non_preamble = [c for c in clauses if c.clause_id != "PREAMBLE"]

    if len(non_preamble) > max_clauses:
        # 采样：优先不同类别各取一条，剩余按顺序补齐
        seen_categories: set[str] = set()
        sampled: list[Clause] = []
        for c in non_preamble:
            cat = c.category.value
            if cat not in seen_categories or len(sampled) < max_clauses:
                sampled.append(c)
                seen_categories.add(cat)
        non_preamble = sampled[:max_clauses]

    lines: list[str] = []
    for c in non_preamble:
        title = f"{c.title}" if c.title else ""
        text = c.text[:800]  # 截断长文本
        lines.append(f"[{c.clause_id}] {title}\n{text}\n")

    # 添加 PREAMBLE（首部元信息）
    preamble = next((c for c in clauses if c.clause_id == "PREAMBLE"), None)
    if preamble:
        lines.insert(0, f"[首部信息]\n{preamble.text[:300]}\n")

    return "\n".join(lines)


def _format_meta(contract_meta: ContractMeta) -> str:
    """格式化合同元信息为 LLM 上下文。"""
    parts = [f"合同类型：{contract_meta.contract_type}"]
    if contract_meta.parties:
        parts.append(f"当事人：{' / '.join(contract_meta.parties[:5])}")
    if contract_meta.total_amount:
        parts.append(f"合同金额：{contract_meta.total_amount:,.0f} 元")
    if contract_meta.term:
        parts.append(f"合同期限：{contract_meta.term}")
    return "\n".join(parts)


# ═══════════════════════════════════════════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════════════════════════════════════════


def run_llm_review(
    clauses: list[Clause],
    *,
    contract_meta: ContractMeta | None = None,
    stance: Stance = Stance.NEUTRAL,
) -> list[ReviewFinding]:
    """对条款列表执行 LLM 合规审查。

    Args:
        clauses: Section 4 产出的 Clause 列表
        contract_meta: Section 2 产出的 ContractMeta
        stance: 审查立场

    Returns:
        ReviewFinding 列表（LLM 视角的风险发现）

    Raises:
        RuntimeError: LLM 不可用（无 API key 或断路器熔断）
        ValueError: LLM 返回格式异常
    """
    non_preamble = [c for c in clauses if c.clause_id != "PREAMBLE"]
    if not non_preamble:
        logger.info("无可审查条款（全部为 PREAMBLE），跳过 LLM 审查")
        return []

    # 构造 prompt
    stance_label = _stance_label(stance)
    system_msg = _SYSTEM_PROMPT.format(stance_party=stance_label)
    clauses_text = _format_clauses(clauses)
    meta_text = _format_meta(contract_meta) if contract_meta else ""

    user_msg = f"""合同基本信息：
{meta_text}

合同条款：
{clauses_text}

请审查以上条款，列出所有法律风险。"""

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]

    # 调用 LLM
    from ..llm import get_client

    try:
        client = get_client()
        result = client.chat_json(messages, temperature=0.1)
    except RuntimeError as exc:
        logger.warning("LLM 不可用（断路器熔断或无 API key）: %s", exc)
        return []
    except Exception as exc:
        logger.error("LLM 审查异常: %s", exc)
        return []

    # 解析结果
    raw_findings: list[dict[str, Any]] = result.get("findings", [])
    if not isinstance(raw_findings, list):
        logger.warning("LLM 返回的 findings 不是数组，忽略")
        return []

    findings: list[ReviewFinding] = []
    for i, rf in enumerate(raw_findings):
        try:
            finding = _parse_finding(rf, stance)
            if finding:
                findings.append(finding)
        except Exception as exc:
            logger.warning("LLM finding #%d 解析失败: %s | raw=%s", i, exc, str(rf)[:200])

    logger.info(
        "LLM 审查完成: %d 条风险 | %d 条条款输入",
        len(findings), len(non_preamble),
    )
    return findings


# ═══════════════════════════════════════════════════════════════════════════════
# 辅助
# ═══════════════════════════════════════════════════════════════════════════════


def _stance_label(stance: Stance) -> str:
    """立场 → 自然语言标签。"""
    return {Stance.PARTY_A: "甲方", Stance.PARTY_B: "乙方", Stance.NEUTRAL: "中立"}[stance]


_RISK_MAP: dict[str, RiskLevel] = {
    "致命": RiskLevel.FATAL,
    "高风险": RiskLevel.HIGH,
    "提示": RiskLevel.WARNING,
    "无": RiskLevel.NONE,
}


def _parse_finding(raw: dict[str, Any], stance: Stance) -> ReviewFinding | None:
    """将 LLM 返回的 dict 解析为 ReviewFinding。"""
    clause_id = str(raw.get("clause_id", "")).strip()
    checkpoint = str(raw.get("checkpoint", "")).strip()
    risk_str = str(raw.get("risk_level", "提示")).strip()
    reason = str(raw.get("reason", "")).strip()
    suggestion = str(raw.get("suggestion", "")).strip()

    # 必需字段检查
    if not checkpoint or not reason:
        return None

    # 风险等级映射
    risk_level = _RISK_MAP.get(risk_str, RiskLevel.WARNING)

    # 法条引用解析
    law_refs: list[LegalReference] = []
    raw_refs = raw.get("law_refs", [])
    if isinstance(raw_refs, list):
        for ref in raw_refs:
            if isinstance(ref, dict):
                law_refs.append(LegalReference(
                    article_no=str(ref.get("article_no", "")).strip(),
                    text="",
                    source=str(ref.get("source", "")).strip(),
                ))

    # 基础置信度：LLM 输出打 0.7，需人工复核
    return ReviewFinding(
        clause_id=clause_id,
        checkpoint=checkpoint,
        stance=stance,
        risk_level=risk_level,
        reason=reason,
        law_refs=law_refs,
        suggestion=suggestion,
        confidence=0.7,
        need_human_review=True,
    )
