"""合规检查异常（Section 13.2）。"""

from __future__ import annotations

from ..core.models import ErrorLevel


class ComplianceError(Exception):
    """合规检查异常（WARNING/DEGRADED）。"""

    def __init__(
        self, detail: str = "", hint: str = "",
        error_level: ErrorLevel = ErrorLevel.WARNING,
    ) -> None:
        self.error_level = error_level
        self.detail = detail
        self.hint = hint
        super().__init__(detail)
