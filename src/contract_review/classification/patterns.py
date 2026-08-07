"""合同分类正则模式与元信息抽取规则（Section 2）。

所有模式均不依赖 LLM，确保快速路径始终可用。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ── 合同类型模式 ──────────────────────────────────────────────────────────────
# 按优先级排列：越靠前越优先匹配


@dataclass
class ContractTypePattern:
    """单个合同类型的匹配规则。"""

    type_name: str  # e.g. "房屋租赁合同"
    aliases: list[str] = field(default_factory=list)  # 别名，如 "租房合同"
    # 标题区高置信关键词（出现在前 200 字符 → confidence 0.95）
    title_keywords: list[str] = field(default_factory=list)
    # 正文匹配关键词（全文搜索，用于 confidence 0.85 或 0.55 兜底）
    body_keywords: list[str] = field(default_factory=list)


CONTRACT_TYPE_PATTERNS: list[ContractTypePattern] = [
    ContractTypePattern(
        type_name="房屋租赁合同",
        aliases=["租房合同", "租赁合同", "商铺租赁", "厂房租赁"],
        title_keywords=["房屋租赁", "租房合同", "租赁合同", "房屋出租"],
        body_keywords=["租赁", "租金", "出租方", "承租方", "押金", "租赁物", "租期"],
    ),
    ContractTypePattern(
        type_name="劳动合同",
        aliases=["劳动用工合同", "聘用合同", "劳务合同"],
        title_keywords=["劳动合同", "劳动用工", "聘用合同", "劳务合同"],
        body_keywords=["劳动", "聘用", "工资", "工时", "社保", "五险一金", "离职", "解除"],
    ),
    ContractTypePattern(
        type_name="买卖合同",
        aliases=["购销合同", "销售合同", "供货合同"],
        title_keywords=["买卖", "购销", "销售合同", "供货合同"],
        body_keywords=["买卖", "交货", "验收", "所有权", "风险转移", "价款"],
    ),
    ContractTypePattern(
        type_name="采购合同",
        aliases=["供货协议", "订货合同"],
        title_keywords=["采购", "供货", "订货"],
        body_keywords=["采购", "供方", "需方", "订单", "交期", "验收标准"],
    ),
    ContractTypePattern(
        type_name="服务合同",
        aliases=["技术服务", "咨询服务", "外包服务"],
        title_keywords=["服务合同", "技术服务", "咨询服务", "外包服务"],
        body_keywords=["服务", "外包", "咨询", "服务费", "服务标准", "SLA"],
    ),
    ContractTypePattern(
        type_name="承揽合同",
        aliases=["加工合同", "定作合同", "加工承揽"],
        title_keywords=["承揽合同", "加工合同", "定作合同", "加工承揽"],
        body_keywords=["承揽", "定作", "加工", "承揽方", "定作方"],
    ),
    ContractTypePattern(
        type_name="技术开发合同",
        aliases=["软件开发合同", "委托开发合同", "技术委托"],
        title_keywords=["技术开发", "软件开发", "委托开发"],
        body_keywords=["开发", "源代码", "技术成果", "验收测试", "交付物"],
    ),
    ContractTypePattern(
        type_name="保密协议",
        aliases=["保密合同", "NDA", "商业秘密保护"],
        title_keywords=["保密协议", "保密合同", "NDA", "商业秘密"],
        body_keywords=["保密", "机密", "商业秘密", "不公开", "保密义务"],
    ),
    ContractTypePattern(
        type_name="借款合同",
        aliases=["贷款合同", "融资协议"],
        title_keywords=["借款合同", "贷款合同", "融资协议"],
        body_keywords=["借款", "贷款", "利率", "还款", "本金", "利息", "担保"],
    ),
    ContractTypePattern(
        type_name="担保合同",
        aliases=["保证合同", "抵押合同", "质押合同"],
        title_keywords=["担保合同", "保证合同", "抵押", "质押"],
        body_keywords=["担保", "保证", "抵押", "质押", "连带责任"],
    ),
    ContractTypePattern(
        type_name="合作协议",
        aliases=["战略合作协议", "框架协议", "合资协议"],
        title_keywords=["合作", "战略合作", "框架协议", "合资"],
        body_keywords=["合作", "合资", "股权", "利润分配", "共同经营"],
    ),
    ContractTypePattern(
        type_name="股权转让协议",
        aliases=["股份转让", "股权交易"],
        title_keywords=["股权转让", "股份转让", "股权交易"],
        body_keywords=["股权", "股份", "转让", "变更登记", "交割"],
    ),
    ContractTypePattern(
        type_name="建设工程合同",
        aliases=["施工合同", "工程承包", "总包合同"],
        title_keywords=["建设工程", "施工合同", "工程承包", "总包"],
        body_keywords=["工程", "施工", "承包", "竣工验收", "质量标准", "工期"],
    ),
]

FALLBACK_TYPE = "通用合同"

# ── 置信度常量 ────────────────────────────────────────────────────────────────

CONFIDENCE_TITLE_MATCH = 0.95
CONFIDENCE_BODY_MATCH = 0.85
CONFIDENCE_KEYWORD_FALLBACK = 0.55
CONFIDENCE_NO_MATCH = 0.30
CONFIDENCE_LLM_MIN = 0.70  # LLM 最低置信度阈值：低于此值仍用正则结果

# OCR 降权系数（Section 0.4）
OCR_CONFIDENCE_MULTIPLIER = 0.8

# 强制人工复核阈值（Section 0.3）
HUMAN_REVIEW_THRESHOLD = 0.7

# 标题区截取长度（字符数）
TITLE_ZONE_LENGTH = 200

# ── 元信息抽取正则 ────────────────────────────────────────────────────────────

# 当事人（甲方/乙方/丙方……支持中文数字前缀）
# 处理 「甲方（出租方）：张三」「甲方：张三」「甲方:张三」 等变体
PARTY_PATTERN = re.compile(
    r"([甲乙丙丁戊己庚辛壬癸]{1,2}方)"
    r"(?:[（(][^）)]*[）)])?"  # 可选的角色描述（出租方/承租方等）
    r"\s*[：:]\s*"
    r"([^\n]{1,50}?)(?:[。，,;\n]|$)"
)

# 角色名前置格式：「转让方（甲方）：XX公司」「卖方：XX公司」
# 覆盖 PARTY_PATTERN 无法匹配的非 [甲乙丙丁...]方 前置格式
_ROLE_NAMES = (
    r"(?:转让方|受让方|卖方|买方|买受人|出卖人|"
    r"出租方|出租人|承租方|承租人|"
    r"承揽方|定作方|"
    r"委托方|受托方|"
    r"发包方|发包人|承包方|承包人|"
    r"贷款人|借款人|"
    r"保证人|担保方|担保人|"
    r"见证方|目标公司|"
    r"用人单位|劳动者|"
    r"披露方|接收方)"
)
ROLE_FIRST_PARTY_PATTERN = re.compile(
    _ROLE_NAMES
    + r"(?:[（(]([甲乙丙丁戊己庚辛壬癸]{1,2}方)[）)])?"
    + r"\s*[：:]\s*"
    + r"([^\n]{1,60}?)(?:[。，,;\n]|$)"
)

# 标的
SUBJECT_PATTERNS: list[re.Pattern] = [
    re.compile(r"标的[：:\s]*(.+?)(?:[。，,;\n]|$)"),
    re.compile(r"项目名称[：:\s]*(.+?)(?:[。，,;\n]|$)"),
    re.compile(r"合同标的[：:\s]*(.+?)(?:[。，,;\n]|$)"),
]

# 金额（含人民币、¥、万/元单位）
# 匹配形如：人民币 200,000 元 / ¥30,000 / 50万元 / 1000 元
AMOUNT_PATTERNS: list[re.Pattern] = [
    # "人民币 X 万元" / "总价 X 元"
    re.compile(
        r"(?:人民币|总价|总金额|合同金额|合同总价|价款|金额)[：:]?\s*[¥￥]?\s*(\d[\d,.]*)\s*(万)?\s*元?"
    ),
    # "¥X" / "￥X万"
    re.compile(r"[¥￥]\s*(\d[\d,.]*)\s*(万)?"),
    # "X元" / "X万元"（独立金额，至少 2 位数字以避免误匹配「第5条」等编号）
    re.compile(r"(?<!\d)(\d[\d,.]{1,})\s*(万)?\s*元"),
]

# 期限
TERM_PATTERNS: list[re.Pattern] = [
    # "自2024年1月1日起至2026年12月31日止"（完整日期范围）
    re.compile(
        r"(?:自\s*)?(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)\s*起?\s*"
        r"(?:至|到|—|——|–)\s*"
        r"(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)"
    ),
    # "期限：3年" / "租期 X 年"
    re.compile(r"(?:期限|租期|合同期限|履行期限|有效期)[：:]?\s*(\d+)\s*年"),
    # "期限：6个月" / "有效期36个月"
    re.compile(r"(?:期限|租期|合同期限|履行期限|有效期|服务期限)[：:]?\s*(\d+)\s*(?:个)?月"),
    # "期限90天" / "提前30天通知"
    re.compile(
        r"(?:期限|提前|不少于|至少|不超过|"
        r"合同期限|租期|履行期限|有效期|服务期限)[：:]?\s*(\d+)\s*天"
    ),
    # "自 2024年1月1日 起"（仅有起始日，无截止日）
    re.compile(r"自\s*(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)\s*起"),
]

# 争议解决关键句定位
DISPUTE_KEYWORD_SEARCH = re.compile(r"仲裁|诉讼|人民法院|法院|管辖")

# ── 辅助函数 ──────────────────────────────────────────────────────────────────


def extract_title_zone(text: str) -> str:
    """截取文本前 N 个字符作为标题区。"""
    return text[:TITLE_ZONE_LENGTH]


def parse_amount_to_float(s: str, has_wan: bool = False) -> float:
    """将金额字符串解析为 float。

    Args:
        s: 数字部分，可能含逗号分隔符（如 "200,000"）
        has_wan: 是否为"万元"单位

    Returns:
        转换后的金额（元）
    """
    cleaned = s.replace(",", "").replace("，", "").replace(" ", "")
    try:
        value = float(cleaned)
    except ValueError:
        return 0.0
    if has_wan:
        value *= 10_000
    return value
