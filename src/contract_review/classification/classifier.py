"""合同分类与元信息抽取主入口（Section 2）。

消费 ImportResult.full_text，产出 ContractMeta。
分类策略：正则快速路径（始终执行）→ LLM 兜底（可选，预留接口）。
"""

from __future__ import annotations

import logging
import re

from ..core.models import ContractMeta, DocumentMeta, ImportResult
from .exceptions import ClassificationError
from .patterns import (
    AMOUNT_PATTERNS,
    CONFIDENCE_BODY_MATCH,
    CONFIDENCE_KEYWORD_FALLBACK,
    CONFIDENCE_LLM_MIN,
    CONFIDENCE_NO_MATCH,
    CONFIDENCE_TITLE_MATCH,
    CONTRACT_TYPE_PATTERNS,
    DISPUTE_KEYWORD_SEARCH,
    FALLBACK_TYPE,
    PARTY_PATTERN,
    ROLE_FIRST_PARTY_PATTERN,
    SUBJECT_PATTERNS,
    TERM_PATTERNS,
    extract_title_zone,
    parse_amount_to_float,
)

logger = logging.getLogger(__name__)


def classify_contract(
    import_result: ImportResult,
    *,
    use_llm: bool = False,
) -> ContractMeta:
    """对合同进行分类并抽取元信息。

    Args:
        import_result: Section 1 产出的 ImportResult
        use_llm: 是否启用 LLM 兜底分类器（当前为预留接口）

    Returns:
        ContractMeta 包含 contract_type、type_confidence、parties 等字段

    Raises:
        ClassificationError: LLM 分类器不可用且正则分类置信度过低（DEGRADED）
    """
    full_text = import_result.full_text
    meta = import_result.meta

    # ── 1. 合同类型识别 ──
    contract_type, type_confidence, method = _classify_type(full_text)

    # LLM 兜底（Section 2.4）
    if use_llm and type_confidence < CONFIDENCE_KEYWORD_FALLBACK:
        try:
            llm_type, llm_conf = _llm_classify(full_text)
            if llm_conf >= type_confidence and llm_conf >= CONFIDENCE_LLM_MIN:
                contract_type = llm_type
                type_confidence = llm_conf
                method = "llm"
        except ClassificationError:
            logger.warning("LLM 分类器不可用，保留正则结果 (type=%s, confidence=%.2f)",
                           contract_type, type_confidence)

    # ── 2. OCR 降权（Section 0.4） ──
    if meta.is_ocr:
        type_confidence *= 0.8
        method += "+ocr_penalty"

    # ── 3. 元信息抽取 ──
    parties = _extract_parties(full_text, meta)
    subject = _extract_subject(full_text)
    total_amount = _extract_total_amount(full_text)
    term = _extract_term(full_text)
    dispute_resolution = _extract_dispute_resolution(full_text)

    # ── 4. 强制人工复核判定（Section 0.3） ──
    need_review, review_reason = _check_human_review(
        type_confidence=type_confidence,
        is_ocr=meta.is_ocr,
    )

    logger.info(
        "合同分类完成: type=%s | confidence=%.2f | method=%s | parties=%d | "
        "amount=%s | term=%s | human_review=%s",
        contract_type, type_confidence, method, len(parties),
        total_amount, term, need_review,
    )

    return ContractMeta(
        contract_type=contract_type,
        type_confidence=round(type_confidence, 4),
        parties=parties,
        subject=subject,
        total_amount=total_amount,
        term=term,
        dispute_resolution=dispute_resolution,
        need_human_review=need_review,
        need_human_review_reason=review_reason,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 合同类型分类
# ═══════════════════════════════════════════════════════════════════════════════


def _classify_type(full_text: str) -> tuple[str, float, str]:
    """合同类型分类（正则）。

    Returns:
        (contract_type, confidence, method)
    """
    if not full_text or not full_text.strip():
        return FALLBACK_TYPE, CONFIDENCE_NO_MATCH, "fallback"

    title_zone = extract_title_zone(full_text)

    # Tier 1：标题区精确匹配
    for pattern in CONTRACT_TYPE_PATTERNS:
        for kw in pattern.title_keywords:
            if kw in title_zone:
                # 检查是否只有一个候选匹配
                candidates = [p for p in CONTRACT_TYPE_PATTERNS
                              if any(k in title_zone for k in p.title_keywords)]
                if len(candidates) == 1:
                    return pattern.type_name, CONFIDENCE_TITLE_MATCH, "regex_title"
                # 多个候选 → 取关键词长度最大者（最具体）
                best = max(candidates,
                           key=lambda p: max(len(k) for k in p.title_keywords
                                             if k in title_zone))
                return best.type_name, CONFIDENCE_BODY_MATCH, "regex_title_multi"

    # Tier 2：正文关键词匹配
    scores: dict[str, int] = {}
    for pattern in CONTRACT_TYPE_PATTERNS:
        score = sum(1 for kw in pattern.body_keywords if kw in full_text)
        if score > 0:
            scores[pattern.type_name] = score

    if scores:
        best_type = max(scores, key=lambda t: scores[t])
        best_score = scores[best_type]
        # 需要至少 2 个关键词命中才算有效
        if best_score >= 2:
            # 按命中数线性映射到 [CONFIDENCE_KEYWORD_FALLBACK, CONFIDENCE_BODY_MATCH)
            max_possible = len(
                [p for p in CONTRACT_TYPE_PATTERNS if p.type_name == best_type][0].body_keywords
            )
            ratio = min(best_score / max(max_possible, 1), 1.0)
            confidence = CONFIDENCE_KEYWORD_FALLBACK + ratio * (
                CONFIDENCE_BODY_MATCH - CONFIDENCE_KEYWORD_FALLBACK
            )
            return best_type, round(confidence, 4), "regex_keyword"

    # Tier 3：兜底
    return FALLBACK_TYPE, CONFIDENCE_NO_MATCH, "fallback"


# ═══════════════════════════════════════════════════════════════════════════════
# 元信息抽取
# ═══════════════════════════════════════════════════════════════════════════════


def _is_party_designation(text: str) -> bool:
    """检查文本是否为当事人代号（甲方/乙方/丙方...）而非实体名称。"""
    return bool(re.match(r"^[甲乙丙丁戊己庚辛壬癸]{1,2}方\s*[（(][^）)]*[）)]?\s*$", text))


def _extract_parties(full_text: str, meta: DocumentMeta) -> list[str]:
    """抽取当事人（甲方/乙方/丙方……）。"""
    matches = PARTY_PATTERN.findall(full_text)
    parties: list[str] = []
    seen = set()

    # 用于拆分紧凑签章行的子模式
    _party_compact_split = re.compile(
        r"\s*(?:[甲乙丙丁戊己庚辛壬癸]{1,2}方)"
        r"(?:[（(][^）)]*[）)])?\s*[：:]\s*"
    )

    for role, name in matches:
        raw_name = name

        # 紧凑签章行拆分：「乙方（盖章）：        丙方（签字）：」
        compact_parts = _party_compact_split.split(raw_name)
        if len(compact_parts) > 1:
            for part in compact_parts:
                part = part.strip()
                part = part.rstrip("，,。；;")
                part = part.strip()
                if len(part) >= 2 and not _is_party_designation(part):
                    if not re.match(r"^[\d\W_]+$", part) and part not in seen:
                        seen.add(part)
                        parties.append(part)
            continue

        # 正常路径：清理 name
        name = name.strip()
        name = name.rstrip("，,。；;")
        name = name.strip()
        # 跳过纯当事人代号（无实体名称）
        if _is_party_designation(name):
            continue
        # 过滤噪声
        if len(name) >= 2 and not re.match(r"^[\d\W_]+$", name):
            if name not in seen:
                seen.add(name)
                parties.append(name)

    # 角色名前置回退：「转让方（甲方）：XX公司」「卖方：XX公司」
    if not parties:
        role_matches = ROLE_FIRST_PARTY_PATTERN.findall(full_text)
        for designation, name in role_matches:
            name = name.strip()
            name = name.rstrip("，,。；;")
            name = name.strip()
            if len(name) >= 2 and not re.match(r"^[\d\W_]+$", name):
                if name not in seen:
                    seen.add(name)
                    parties.append(name)

    # 按立场调整顺序：审查方优先
    if meta.stance.value not in ("甲方", "中立"):
        parties = sorted(
            parties,
            key=lambda n: (0 if n not in parties[:1] else 1, parties.index(n) if n in parties else 999),
        )

    return parties


def _extract_subject(full_text: str) -> str | None:
    """抽取合同标的。"""
    for pattern in SUBJECT_PATTERNS:
        m = pattern.search(full_text)
        if m:
            subject = m.group(1).strip()
            if len(subject) >= 2:
                return subject
    return None


def _extract_total_amount(full_text: str) -> float | None:
    """抽取合同总金额。返回最大金额值（假设总金额通常是最大那个）。"""
    candidates: list[float] = []

    for pattern in AMOUNT_PATTERNS:
        for m in pattern.finditer(full_text):
            num_str = m.group(1)
            has_wan = bool(m.lastindex and m.lastindex >= 2 and m.group(2) == "万")
            value = parse_amount_to_float(num_str, has_wan)
            if value > 0:
                candidates.append(value)

    if not candidates:
        return None

    # 返回最大值作为总金额
    return max(candidates)


def _extract_term(full_text: str) -> str | None:
    """抽取合同履行期限。"""
    # 优先匹配完整日期范围（两个日期组）
    for pattern in TERM_PATTERNS:
        m = pattern.search(full_text)
        if m:
            if m.lastindex and m.lastindex >= 2 and m.group(2):
                # 日期范围：YYYY年M月D日 至 YYYY年M月D日
                return f"{m.group(1)}至{m.group(2)}"
            elif m.group(1):
                # X年 或 自YYYY年M月D日起
                return m.group(0).strip()

    return None


def _extract_dispute_resolution(full_text: str) -> str | None:
    """抽取争议解决方式。

    在文档尾部搜索「仲裁」「诉讼」「管辖」等关键词，
    截取包含关键词的句子或短语。
    """
    # 优先搜索文档后 30%（争议解决条款通常在末尾）
    tail_start = max(0, len(full_text) - int(len(full_text) * 0.3))
    tail_text = full_text[tail_start:]

    m = DISPUTE_KEYWORD_SEARCH.search(tail_text)
    if not m:
        # 回退：全文搜索
        m = DISPUTE_KEYWORD_SEARCH.search(full_text)
        if not m:
            return None
        search_text = full_text
        pos = m.start()
    else:
        search_text = tail_text
        pos = m.start()

    # 从关键词位置向前后扩展，截取一个完整的句子片段
    # 向左扩展到最近的句号/换行或 40 字符
    left_bound = max(0, pos - 40)
    left = search_text[left_bound:pos]
    left = left.lstrip("。，,；;\n ")

    # 向右扩展
    right_start = pos + len(m.group())
    right_end = min(len(search_text), right_start + 80)
    right = search_text[right_start:right_end]

    # 在右侧截断到第一个句号
    for sep in "。\n":
        idx = right.find(sep)
        if idx > 0:
            right = right[:idx]
            break

    clause = (left + m.group() + right).strip()

    # 清理：去掉不完整的前缀
    for sep in "。\n，,；;":
        idx = clause.find(sep)
        if 0 < idx < 15:  # 前 15 字符内有分隔符 → 从分隔符后开始
            clause = clause[idx + 1:].strip()
            break

    # 检测方式
    methods: list[str] = []
    has_arbitration = "仲裁" in clause
    has_litigation = "诉讼" in clause or "法院" in clause

    if has_arbitration:
        # 提取仲裁机构
        arb_match = re.search(r"(.+?)(?:仲裁委员会|仲裁院|仲裁机构)", clause)
        if arb_match:
            methods.append(f"仲裁：{arb_match.group(0).strip()}")
        else:
            methods.append("仲裁")
    if has_litigation:
        # 提取管辖法院
        court_match = re.search(
            r"([^\s，,。]{2,}?(?:人民法院|法院))",
            clause,
        )
        if court_match:
            methods.append(f"诉讼：{court_match.group(1).strip()}")
        else:
            methods.append("诉讼")

    # 检测地点
    venue_pattern = re.compile(
        r"(北京|上海|广州|深圳|天津|重庆|杭州|南京|武汉|成都|西安|苏州"
        r"|长沙|郑州|青岛|大连|厦门|宁波|合肥|福州|贵阳|昆明|南宁"
        r"|哈尔滨|长春|沈阳|石家庄|太原|济南|南昌|海口)"
    )
    venue_m = venue_pattern.search(clause)
    venue = f"（{venue_m.group(1)}）" if venue_m else ""

    if methods:
        return "；".join(methods) + venue

    # 只有关键词但无法确定具体方式 → 返回关键词上下文
    return clause if len(clause) >= 5 else None


# ═══════════════════════════════════════════════════════════════════════════════
# 人工复核判定
# ═══════════════════════════════════════════════════════════════════════════════

HUMAN_REVIEW_THRESHOLD = 0.7


def _check_human_review(
    *,
    type_confidence: float,
    is_ocr: bool = False,
) -> tuple[bool, str]:
    """检查是否满足强制人工复核条件（Section 0.3）。

    Returns:
        (need_human_review, reason)
    """
    reasons: list[str] = []

    if is_ocr:
        reasons.append("OCR 文档，按 Section 0.3 强制人工复核")

    if type_confidence < HUMAN_REVIEW_THRESHOLD:
        reasons.append(
            f"合同分类置信度 ({type_confidence:.2f}) 低于阈值 ({HUMAN_REVIEW_THRESHOLD})"
        )

    if reasons:
        return True, "；".join(reasons)
    return False, ""


# ═══════════════════════════════════════════════════════════════════════════════
# LLM 兜底（Section 2.4）
# ═══════════════════════════════════════════════════════════════════════════════

# 合同类型列表（从 patterns 提取，供 LLM prompt 使用）
_LLM_CONTRACT_TYPES = [
    "房屋租赁合同",
    "劳动合同",
    "买卖合同",
    "采购合同",
    "服务合同",
    "技术开发合同",
    "保密协议",
    "借款合同",
    "担保合同",
    "合作协议",
    "股权转让协议",
    "建设工程合同",
    "通用合同",
]


def _llm_classify(full_text: str) -> tuple[str, float]:
    """LLM 分类器兜底——调用 DeepSeek API 做合同类型识别。

    Args:
        full_text: 合同全文

    Returns:
        (contract_type, confidence)

    Raises:
        ClassificationError: LLM 不可用或返回无效结果
    """
    from ..llm import get_client

    # 截取前 2000 字符——足够分类判断
    snippet = full_text[:2000]

    system_prompt = (
        "你是一位专业的合同审查律师。请根据以下合同文本片段，识别合同的类型。\n\n"
        "可选合同类型（必须从中选择一项）：\n"
        + "\n".join(f"  - {t}" for t in _LLM_CONTRACT_TYPES)
        + "\n\n"
        "请返回 JSON 格式，包含以下字段：\n"
        '  - contract_type: 合同类型（必须从上述列表中选择）\n'
        '  - confidence: 置信度（0.0-1.0 之间的小数）\n'
        '  - reason: 判断依据（一句话说明为什么选择该类型）'
    )

    user_prompt = f"请识别以下合同的类型：\n\n{snippet}"

    try:
        client = get_client()
        result = client.chat_json([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])

        contract_type = str(result.get("contract_type", "")).strip()
        confidence = float(result.get("confidence", 0.5))

        # 校验：类型必须在列表中
        if contract_type not in _LLM_CONTRACT_TYPES:
            # 尝试模糊匹配
            for t in _LLM_CONTRACT_TYPES:
                if t in contract_type or contract_type in t:
                    contract_type = t
                    break
            else:
                raise ClassificationError(
                    detail=f"LLM 返回了未知合同类型: {contract_type}",
                    hint="LLM 分类器返回的类型不在预定义列表中",
                )

        # 校验：置信度范围
        confidence = max(0.0, min(1.0, confidence))

        logger.info(
            "LLM 分类完成: type=%s confidence=%.2f",
            contract_type, confidence,
        )
        return contract_type, confidence

    except ClassificationError:
        raise
    except ValueError as e:
        # chat_json 解析失败
        raise ClassificationError(
            detail=f"LLM 返回格式异常: {e}",
            hint="LLM 返回了非 JSON 内容，保留正则分类结果",
        ) from e
    except RuntimeError as e:
        # 断路器熔断
        raise ClassificationError(
            detail=f"LLM 调用被熔断: {e}",
            hint="连续多次调用失败，断路器已打开。等待 30 秒后重试。",
        ) from e
    except Exception as e:
        raise ClassificationError(
            detail=f"LLM 调用失败: {e}",
            hint="请检查 DEEPSEEK_API_KEY 环境变量和网络连接",
        ) from e
