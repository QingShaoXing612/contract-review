"""合同分类异常（Section 13.2）。

合同分类失败为 DEGRADED 级——降级为正则分类 + 标低置信度，
不阻断管线。
"""

from __future__ import annotations

from ..core.models import ErrorLevel


class ClassificationError(Exception):
    """合同分类异常（DEGRADED）。

    分类失败不阻断管线，降级为正则兜底 + 低置信度。
    """

    def __init__(self, detail: str = "", hint: str = "") -> None:
        self.error_level = ErrorLevel.DEGRADED
        self.detail = detail
        self.hint = hint
        super().__init__(detail)
