"""合同导入异常（Section 13.2）。

错误分级对标 Section 13.1：
    BLOCKING — 致命错误，立即中止并返回错误信息给用户
"""

from __future__ import annotations

from ..core.models import ErrorLevel


class ParseError(Exception):
    """合同解析异常基类。

    Attributes:
        error_level: 对标 Section 13.1 的错误分级
        detail: 面向用户的错误详情（中文）
        hint: 排查建议（中文）
    """

    def __init__(
        self,
        *,
        error_level: ErrorLevel = ErrorLevel.BLOCKING,
        detail: str = "",
        hint: str = "",
    ) -> None:
        self.error_level = error_level
        self.detail = detail
        self.hint = hint
        super().__init__(detail)


class EncryptedPDFError(ParseError):
    """PDF 加密无法打开（BLOCKING）。"""

    def __init__(self, file_path: str) -> None:
        super().__init__(
            error_level=ErrorLevel.BLOCKING,
            detail=f"PDF 文件已加密，无法打开: {file_path}",
            hint="请提供文档密码或解除 PDF 保护后重新上传",
        )


class OCRFailureError(ParseError):
    """OCR 全部失败（BLOCKING）。"""

    def __init__(self, file_path: str) -> None:
        super().__init__(
            error_level=ErrorLevel.BLOCKING,
            detail=f"OCR 识别失败，无法从文件中提取文本: {file_path}",
            hint="请上传文字版 PDF 或 Word 文档，确保文件清晰可读",
        )


class UnsupportedFormatError(ParseError):
    """不支持的文件格式（BLOCKING）。"""

    def __init__(self, extension: str) -> None:
        super().__init__(
            error_level=ErrorLevel.BLOCKING,
            detail=f"不支持的文件格式: {extension}",
            hint="请上传 PDF、DOCX 或图片格式（PNG/JPG/TIFF）的合同文件",
        )
