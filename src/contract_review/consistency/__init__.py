"""跨条款全局一致性分析（Section 8）。检测金额冲突、日期矛盾、主体不一致。"""

from .checker import analyze_consistency  # noqa: F401
from .exceptions import ConsistencyError  # noqa: F401
