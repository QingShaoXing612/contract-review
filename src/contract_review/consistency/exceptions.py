"""一致性分析异常（Section 13.2）。"""
from __future__ import annotations
from ..core.models import ErrorLevel

class ConsistencyError(Exception):
    def __init__(self, detail: str = "", hint: str = "") -> None:
        self.error_level = ErrorLevel.WARNING
        self.detail = detail
        self.hint = hint
        super().__init__(detail)
