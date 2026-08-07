"""合同审查 AI Agent — CLI 入口。

用法:
    python main.py <合同文件路径> [选项]

示例:
    python main.py contract.pdf                         # 默认中立立场，文本输出
    python main.py contract.docx --stance 乙方           # 乙方立场审查
    python main.py contract.pdf -o report.json -f json  # JSON 输出到文件
    python main.py contract.pdf -v                       # 详细日志
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from loguru import logger

from contract_review import __version__
from contract_review.orchestration import run_pipeline
from contract_review.importing.exceptions import (
    EncryptedPDFError,
    OCRFailureError,
    ParseError,
    UnsupportedFormatError,
)


# ═══════════════════════════════════════════════════════════════════════════════
# 日志配置
# ═══════════════════════════════════════════════════════════════════════════════


def setup_logging(verbose: bool = False) -> None:
    """配置 loguru 日志输出。"""
    logger.remove()
    level = "DEBUG" if verbose else "INFO"
    fmt = (
        "<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>"
        if verbose
        else "<level>{level: <8}</level> | <level>{message}</level>"
    )
    logger.add(sys.stderr, level=level, format=fmt, colorize=True)


def _safe_print(*args: object, **kwargs: object) -> None:
    """编码安全的 print——Windows GBK 终端回退为 replace 策略。"""
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "utf-8"
        safe_args = tuple(
            str(a).encode(encoding, errors="replace").decode(encoding)
            if isinstance(a, str) else a
            for a in args
        )
        print(*safe_args, **kwargs)


# ═══════════════════════════════════════════════════════════════════════════════
# CLI 参数解析
# ═══════════════════════════════════════════════════════════════════════════════


def build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="contract-review",
        description="合同审查 AI Agent — 全流程自动化合同审查系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py contract.pdf                       # 默认文本输出
  python main.py contract.docx --stance 乙方         # 乙方立场审查
  python main.py contract.pdf -o report.json -f json  # JSON 输出
  python main.py contract.pdf -v                     # 详细日志
        """,
    )

    parser.add_argument(
        "file",
        type=str,
        help="合同文件路径（支持 PDF / DOCX / 图片）",
    )
    parser.add_argument(
        "--stance", "-s",
        type=str,
        choices=["甲方", "乙方", "中立"],
        default="中立",
        help="审查立场（默认：中立）",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="输出文件路径（默认：stdout）",
    )
    parser.add_argument(
        "--format", "-f",
        type=str,
        choices=["text", "json"],
        default="text",
        help="输出格式（默认：text）",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细调试日志",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="严格模式：评分 < 50 时返回非零退出码（供 CI 流水线使用）",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="启用 LLM 增强（分类兜底 + 条款结构化抽取，需设置 DEEPSEEK_API_KEY 环境变量）",
    )
    parser.add_argument(
        "--version", "-V",
        action="version",
        version=f"contract-review {__version__}",
    )

    return parser


# ═══════════════════════════════════════════════════════════════════════════════
# 输出格式化
# ═══════════════════════════════════════════════════════════════════════════════

RISK_ICON = {"致命": "🔴", "高风险": "🟠", "提示": "🟡", "无": "⚪"}

CATEGORY_ICON = {
    "违约责任": "⚡",
    "付款与结算": "💰",
    "交付与验收": "📦",
    "保密": "🔒",
    "知识产权": "🧠",
    "争议解决": "⚖️",
    "期限与终止": "📅",
    "定义": "📖",
    "通用": "📄",
}


def _score_grade(score: float) -> str:
    """评分 → 等级标签。"""
    if score >= 90:
        return "优秀 🟢"
    elif score >= 70:
        return "一般 🟡"
    elif score >= 50:
        return "较差 🟠"
    else:
        return "危险 🔴"


def format_text_output(result: dict) -> str:
    """格式化人类可读的文本报告。"""
    report = result["report"]
    meta = result["contract_meta"]
    findings: list = result["findings"]
    global_issues: list = result["global_issues"]
    clauses: list = result["clauses"]
    ir = result["import_result"]

    lines = []
    sep = "=" * 60
    sub = "-" * 60

    # ── 头部 ──
    lines.append(sep)
    lines.append("  合同审查报告")
    lines.append(sep)
    lines.append("")

    # ── 合同信息 ──
    lines.append("【合同信息】")
    lines.append(f"  文件名称：{ir.source_filename}")
    lines.append(f"  文件格式：{ir.source_format}")
    lines.append(f"  审查立场：{ir.meta.stance.value}")
    lines.append(f"  合同类型：{meta.contract_type}（置信度 {meta.type_confidence:.0%}）")
    if meta.parties:
        lines.append(f"  当事方：{' / '.join(meta.parties)}")
    if meta.total_amount:
        lines.append(f"  合同金额：{meta.total_amount:,.2f} 元")
    if meta.term:
        lines.append(f"  合同期限：{meta.term}")
    if meta.dispute_resolution:
        lines.append(f"  争议解决：{meta.dispute_resolution}")
    if ir.meta.is_ocr:
        lines.append(f"  ⚠️ OCR 识别件（置信度已降权）")
    lines.append("")

    # ── 综合评分 ──
    score = report.score
    lines.append(f"【综合评分】{score:.0f} / 100  {_score_grade(score)}")
    lines.append(f"  {report.summary}")
    lines.append("")

    # ── 审查发现 ──
    if findings:
        lines.append(f"【审查发现】共 {len(findings)} 项")
        lines.append(sub)
        for level in ["致命", "高风险", "提示"]:
            level_findings = [f for f in findings if str(f.risk_level.value) == level]
            if not level_findings:
                continue
            icon = RISK_ICON.get(level, "⚪")
            lines.append(f"  {icon} {level}（{len(level_findings)} 项）：")
            for i, f_item in enumerate(level_findings, 1):
                clause_tag = f"[{f_item.clause_id}]" if f_item.clause_id else "[全局]"
                lines.append(f"    {i}. {clause_tag} {f_item.checkpoint}")
                if f_item.reason:
                    lines.append(f"       原因：{f_item.reason}")
                if f_item.suggestion:
                    lines.append(f"       建议：{f_item.suggestion}")
                if f_item.need_human_review:
                    lines.append(f"       ⚠️ 需人工复核（置信度 {f_item.confidence:.0%}）")
            lines.append("")
    else:
        lines.append("【审查发现】未发现风险项 ✅")
        lines.append("")

    # ── 全局一致性 ──
    if global_issues:
        lines.append(f"【全局一致性问题】共 {len(global_issues)} 项")
        lines.append(sub)
        for i, gi in enumerate(global_issues, 1):
            icon = RISK_ICON.get(str(gi.risk_level.value), "⚪")
            lines.append(f"  {icon} [{gi.issue_type}] {gi.description}")
            if gi.related_clause_ids:
                lines.append(f"     涉及条款：{', '.join(gi.related_clause_ids)}")
            if gi.suggestion:
                lines.append(f"     建议：{gi.suggestion}")
        lines.append("")

    # ── 条款概览 ──
    lines.append(f"【条款概览】共 {len(clauses)} 个条款单元")
    lines.append(sub)
    for c in clauses:
        cat = str(c.category.value) if hasattr(c.category, "value") else str(c.category)
        icon = CATEGORY_ICON.get(cat, "📄")
        title = c.title or c.clause_id
        lines.append(f"  {icon} [{c.clause_id}] {title}")
    lines.append("")

    # ── 尾部 ──
    lines.append(sep)
    lines.append("  审查完成")
    lines.append(sep)

    return "\n".join(lines)


def format_json_output(result: dict) -> str:
    """格式化 JSON 输出（结构化，适合程序消费）。"""
    report = result["report"]
    ir = result["import_result"]

    output = {
        "score": report.score,
        "summary": report.summary,
        "contract_type": report.contract_meta.contract_type,
        "type_confidence": report.contract_meta.type_confidence,
        "stance": ir.meta.stance.value,
        "parties": report.contract_meta.parties,
        "total_amount": report.contract_meta.total_amount,
        "term": report.contract_meta.term,
        "dispute_resolution": report.contract_meta.dispute_resolution,
        "source_filename": ir.source_filename,
        "source_format": ir.source_format,
        "is_ocr": ir.meta.is_ocr,
        "clause_count": len(result["clauses"]),
        "findings": [
            {
                "clause_id": f.clause_id,
                "checkpoint": f.checkpoint,
                "risk_level": str(f.risk_level.value),
                "reason": f.reason,
                "suggestion": f.suggestion,
                "confidence": f.confidence,
                "need_human_review": f.need_human_review,
            }
            for f in result["findings"]
        ],
        "global_issues": [
            {
                "issue_type": gi.issue_type,
                "description": gi.description,
                "risk_level": str(gi.risk_level.value),
                "suggestion": gi.suggestion,
                "related_clause_ids": gi.related_clause_ids,
            }
            for gi in result["global_issues"]
        ],
        "clauses": [
            {
                "clause_id": c.clause_id,
                "title": c.title,
                "category": str(c.category.value),
                "page": list(c.page),
            }
            for c in result["clauses"]
        ],
    }

    return json.dumps(output, ensure_ascii=False, indent=2)


# ═══════════════════════════════════════════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════════════════════════════════════════


def main() -> None:
    """CLI 主入口。"""
    parser = build_parser()
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    # 验证文件存在
    file_path = Path(args.file)
    if not file_path.exists():
        logger.error("文件不存在: {}", args.file)
        sys.exit(1)

    logger.info("开始审查: {}", file_path.name)
    logger.info("审查立场: {}", args.stance)
    logger.debug("文件路径: {}", file_path.absolute())

    # ── 运行管线 ──
    try:
        result = run_pipeline(str(file_path), stance=args.stance, use_llm=args.llm)
    except UnsupportedFormatError:
        logger.error(
            "不支持的文件格式: {}（支持 PDF / DOCX / PNG / JPG）",
            file_path.suffix,
        )
        sys.exit(2)
    except EncryptedPDFError:
        logger.error("PDF 已加密，无法解析。请先解密后再试。")
        sys.exit(3)
    except OCRFailureError as e:
        logger.error("OCR 识别失败: {}。请确认 Tesseract 已安装且 chi_sim 语言包可用。", e)
        sys.exit(4)
    except ParseError as e:
        logger.error("文件解析失败 [{}]: {}", e.error_level.value, e)
        sys.exit(5)
    except Exception:
        logger.exception("审查过程发生未预期错误")
        sys.exit(6)

    # ── 格式化输出 ──
    if args.format == "json":
        output_text = format_json_output(result)
    else:
        output_text = format_text_output(result)

    # ── 输出 ──
    if args.output:
        output_path = Path(args.output)
        output_path.write_text(output_text, encoding="utf-8")
        logger.info("报告已保存到: {}", output_path)
        # 控制台只打印一行摘要
        report = result["report"]
        _safe_print(f"报告已保存到: {output_path}")
        _safe_print(f"   综合评分: {report.score:.0f}/100 | {report.summary}")
    else:
        _safe_print(output_text)

    # ── 退出码：strict 模式下评分 < 50 返回 1（供 CI/脚本判断）──
    if args.strict and result["report"].score < 50:
        sys.exit(1)


if __name__ == "__main__":
    main()
