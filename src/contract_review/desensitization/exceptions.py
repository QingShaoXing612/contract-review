"""脱敏异常（Section 13.2）。

脱敏失败为 BLOCKING 级——脱敏始终开启，NER 不可用则无法安全送审。
"""

from __future__ import annotations

from ..core.models import ErrorLevel


class DesensitizationError(Exception):
    """脱敏异常（BLOCKING）。

    脱敏是强制步骤（Section 0.1），失败时整个管线无法安全继续。
    """

    def __init__(self, detail: str = "", hint: str = "") -> None:
        self.error_level = ErrorLevel.BLOCKING
        self.detail = detail
        self.hint = hint
        super().__init__(detail)