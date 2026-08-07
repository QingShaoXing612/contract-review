"""全流程共用数据模型。

定义贯穿管线的核心数据结构，确保各模块之间的契约明确。
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

# ── 枚举 ────────────────────────────────────────────────────────────────────


class Stance(StrEnum):
    """审查立场（Section 0.2）。"""

    PARTY_A = "甲方"
    PARTY_B = "乙方"
    NEUTRAL = "中立"


class RiskLevel(StrEnum):
    """风险等级。"""

    FATAL = "致命"
    HIGH = "高风险"
    WARNING = "提示"
    NONE = "无"


class ReviewScenario(StrEnum):
    """审查场景标记（影响法条时点判断，Section 7.1）。"""

    EXISTING = "存量旧合同"  # ref_date = 签订日
    NEW = "待签新合同"  # ref_date = 当前日


class ErrorLevel(StrEnum):
    """错误分级（Section 13.1）。"""

    WARNING = "WARNING"
    DEGRADED = "DEGRADED"
    BLOCKING = "BLOCKING"


class KnowledgeType(StrEnum):
    """知识库条目类型（Section 6.2）。"""

    LAW = "law"
    STANDARD = "standard"
    TEMPLATE = "template"
    CASE = "case"


class ClauseCategory(StrEnum):
    """条款类别（Section 4 预标注分类）。"""

    LIABILITY = "违约责任"
    PAYMENT = "付款与结算"
    DELIVERY = "交付与验收"
    CONFIDENTIALITY = "保密"
    IP = "知识产权"
    DISPUTE = "争议解决"
    TERM = "期限与终止"
    DEFINITION = "定义"
    GENERAL = "通用"


# ── 脱敏 ────────────────────────────────────────────────────────────────────


class DesensitizeSpan(BaseModel):
    """单个脱敏映射条目（Section 3）。"""

    char_span: tuple[int, int]
    type: str  # party_name, bank_account, id_number, phone, address...
    placeholder: str
    entity_id: str  # 稳定 ID，跨条款可比（如 P1, B1）


class DesensitizeMap(BaseModel):
    """脱敏映射表（Section 3），与原文并存，不替换原文。"""

    spans: list[DesensitizeSpan] = Field(default_factory=list)


# ── 文档与切块 ──────────────────────────────────────────────────────────────


class DocumentMeta(BaseModel):
    """文档级元数据（Section 1）。"""

    is_ocr: bool = False
    stance: Stance = Stance.NEUTRAL
    sign_date: str | None = None
    perform_place: str | None = None
    review_scenario: ReviewScenario = ReviewScenario.NEW


class PageSpan(BaseModel):
    """单页与字符偏移的映射（Section 1）。"""

    page: int
    char_start: int
    char_end: int


class ImportResult(BaseModel):
    """合同文件导入结果（Section 1）。

    输出给下游模块：full_text 是唯一 offset 基准，page_map 供定位用。
    """

    full_text: str
    page_map: list[PageSpan] = Field(default_factory=list)
    meta: DocumentMeta = Field(default_factory=DocumentMeta)
    source_filename: str = ""
    source_format: str = ""  # pdf / docx / image


class ContractMeta(BaseModel):
    """合同级元信息（Section 2）。"""

    contract_type: str = ""
    type_confidence: float = 0.0
    parties: list[str] = Field(default_factory=list)
    subject: str | None = None
    total_amount: float | None = None
    term: str | None = None
    dispute_resolution: str | None = None
    need_human_review: bool = False
    need_human_review_reason: str = ""


class Clause(BaseModel):
    """条款单元（Section 4）。"""

    clause_id: str
    parent_id: str | None = None
    parent_title: str | None = None
    level: int = 0
    title: str = ""
    text: str = ""
    type: str = "clause"  # clause / table / preamble / definition
    category: ClauseCategory = ClauseCategory.GENERAL
    category_confidence: float = 0.0
    page: tuple[int, int] = (1, 1)
    char_span: tuple[int, int] = (0, 0)
    referenced_terms: list[str] = Field(default_factory=list)
    table_data: dict[str, Any] | None = None
    confidence: float = 1.0
    need_human_review: bool = False


# ── 审查结果 ────────────────────────────────────────────────────────────────


class LegalReference(BaseModel):
    """法条引用。"""

    article_no: str
    text: str
    source: str = ""
    effective_date: str = ""
    invalid_date: str = ""


class ReviewFinding(BaseModel):
    """单条审查发现（Section 7）。"""

    clause_id: str
    checkpoint: str  # 对应的审查清单项
    stance: Stance = Stance.NEUTRAL
    risk_level: RiskLevel = RiskLevel.NONE
    reason: str = ""
    law_refs: list[LegalReference] = Field(default_factory=list)
    suggestion: str = ""
    confidence: float = 0.0
    need_human_review: bool = False


class GlobalIssue(BaseModel):
    """全局一致性问题（Section 8）。"""

    issue_type: str  # conflict / missing_clause / party_mismatch
    description: str
    related_clause_ids: list[str] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.NONE
    suggestion: str = ""


# ── 交叉验证 ────────────────────────────────────────────────────────────────


class ValidationResult(BaseModel):
    """交叉验证结果（Section 5）。"""

    rule_id: str  # e.g. "CV-01"
    rule_name: str  # e.g. "租金总额=月租金×月数"
    clause_ids: list[str] = Field(default_factory=list)
    expected: str = ""  # 期望值描述
    actual: str = ""  # 实际值描述
    deviation: float | None = None  # 偏差百分比（0.01 = 1%）
    risk_level: RiskLevel = RiskLevel.NONE
    need_human_review: bool = False


# ── 报告 ────────────────────────────────────────────────────────────────────


class ContractReviewReport(BaseModel):
    """合同审查报告（Section 9）。"""

    contract_meta: ContractMeta
    document_meta: DocumentMeta
    findings: list[ReviewFinding]
    global_issues: list[GlobalIssue]
    score: float = 100.0  # 加权扣分制，满分 100
    summary: str = ""
