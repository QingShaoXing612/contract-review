"""合同文件导入与预处理（Section 1）。

提供统一入口 ``parse_contract()``，支持 PDF / DOCX / 图片格式。
"""

from ..core.models import ImportResult, PageSpan  # noqa: F401 — 重新导出方便外部使用
from .exceptions import (  # noqa: F401
    EncryptedPDFError,
    OCRFailureError,
    ParseError,
    UnsupportedFormatError,
)
from .parser import parse_contract  # noqa: F401
