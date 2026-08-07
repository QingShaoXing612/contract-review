"""合同切块异常（Section 13.2）。

切块失败为 WARNING 级——单次切块失败不阻塞其余条款。
"""

from __future__ import annotations

from ..core.models import ErrorLevel


class ChunkingError(Exception):
    """合同切块异常（WARNING）。

    切块失败不阻断管线，标记 need_human_review 并继续处理其余条款。
    """

    def __init__(self, detail: str = "", hint: str = "") -> None:
        self.error_level = ErrorLevel.WARNING
        self.detail = detail
        self.hint = hint
        super().__init__(detail)
