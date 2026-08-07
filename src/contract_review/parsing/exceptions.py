"""条款解析异常（Section 13.2）。

解析失败为 WARNING 级——单条失败不阻塞其余条款。
"""

from __future__ import annotations

from ..core.models import ErrorLevel


class ParsingError(Exception):
    """条款解析异常（WARNING）。"""

    def __init__(self, detail: str = "", hint: str = "") -> None:
        self.error_level = ErrorLevel.WARNING
        self.detail = detail
        self.hint = hint
        super().__init__(detail)
