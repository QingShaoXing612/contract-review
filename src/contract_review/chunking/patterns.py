"""合同编号识别模式与中文数字转换（Section 4）。

覆盖中文合同典型五级编号体系：
  章(0) > 条(1) > 款(2) > 项(3) > 目(4)
"""

from __future__ import annotations

import re

# ═══════════════════════════════════════════════════════════════════════════════
# 层级编号正则
# ═══════════════════════════════════════════════════════════════════════════════
# 每个 (level, re.Pattern)，从粗到细排列
# 注意：匹配的是行首编号，行中编号（如引用"见第X条"）不触发

LEVEL_PATTERNS: list[tuple[int, re.Pattern]] = [
    # 章 (level 0)
    (0, re.compile(r"^第\s*[一二三四五六七八九十百]+\s*[章节]")),
    # 条 (level 1) ← 多数合同的主切分层
    (1, re.compile(r"^第\s*[一二三四五六七八九十百]+\s*条")),
    # 款 (level 2)：中文数字 + 顿号或点
    (2, re.compile(r"^[一二三四五六七八九十]+\s*[、.]")),
    # 项 (level 3)：括号中文数字
    (3, re.compile(r"^[（(]\s*[一二三四五六七八九十]+\s*[）)]")),
    # 目 (level 4)：括号阿拉伯数字
    (4, re.compile(r"^[（(]\s*\d+\s*[）)]")),
    # 目 (level 4)：阿拉伯多级 3.1.1
    (4, re.compile(r"^\d+\.\d+\.\d+")),
    # 项 (level 3)：阿拉伯两级 3.1（不含后续点号）
    (3, re.compile(r"^\d+\.\d+(?!\.\d)")),
    # 款 (level 2)：阿拉伯一级 1.（后面跟空格或汉字）
    (2, re.compile(r"^\d+\.(?=\s|\S)")),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 中文数字 → 整数转换
# ═══════════════════════════════════════════════════════════════════════════════

_CN_NUM: dict[str, int] = {
    "零": 0,
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}


def marker_to_int(marker: str) -> int | None:
    """将中文/阿拉伯编号归一化为整数。

    支持：
      - 阿拉伯数字：1、2、3.1（取整数部分）
      - 中文数字：一、二、十、十一、二十、一百零五、一千二百
    """
    marker = marker.strip().rstrip("、.。)） ")

    if not marker:
        return None

    # 阿拉伯数字路径
    if marker[0].isdigit():
        try:
            return int(marker.split(".")[0])
        except ValueError:
            return None

    # 纯中文数字 1-10
    if marker in _CN_NUM:
        return _CN_NUM[marker]

    # 复合中文数字：支持千、百、十位 + 零占位
    result = 0
    remaining = marker

    if "千" in remaining:
        parts = remaining.split("千", 1)
        result += _CN_NUM.get(parts[0], 1) * 1000
        remaining = parts[1] if len(parts) > 1 else ""

    if "百" in remaining:
        parts = remaining.split("百", 1)
        result += _CN_NUM.get(parts[0], 1) * 100
        remaining = parts[1] if len(parts) > 1 else ""

    if "十" in remaining:
        parts = remaining.split("十", 1)
        tens = _CN_NUM.get(parts[0], 1) if parts[0] else 1
        result += tens * 10
        remaining = parts[1] if len(parts) > 1 else ""
        if remaining:
            # 去除零占位符
            remaining = remaining.lstrip("零")
            if remaining:
                result += _CN_NUM.get(remaining, 0)
    elif remaining:
        # 零占位符剥离后取个位数
        remaining = remaining.lstrip("零")
        if remaining:
            result += _CN_NUM.get(remaining, 0)

    return result if result > 0 else None


def detect_level(line: str) -> tuple[int | None, str]:
    """检测行首编号的层级和标记文本。

    Returns:
        (level, marker) — 无编号时返回 (None, "")
    """
    line = line.strip()
    for level, pattern in LEVEL_PATTERNS:
        m = pattern.match(line)
        if m:
            return level, m.group().strip()
    return None, ""


# ═══════════════════════════════════════════════════════════════════════════════
# 条款类别预标注关键词
# ═══════════════════════════════════════════════════════════════════════════════

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "违约责任": ["违约", "罚金", "赔偿", "滞纳金", "解除合同"],
    "付款与结算": ["付款", "支付", "结算", "价款", "发票"],
    "交付与验收": ["交付", "验收", "交货", "运输"],
    "保密": ["保密", "机密", "商业秘密", "不公开"],
    "知识产权": ["知识产权", "专利", "商标", "著作权", "许可"],
    "争议解决": ["仲裁", "诉讼", "管辖", "争议", "法律适用"],
    "期限与终止": ["期限", "终止", "续约", "解除"],
    "定义": ["定义", "含义", "指"],
}
