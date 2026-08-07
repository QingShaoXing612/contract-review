"""合同信息脱敏（Section 3）—— 视图层，始终开启。

提供 desensitize() 检测敏感信息生成映射表，apply_desensitization() 即时替换。
不修改原文 full_text，不影响 offset 定位。
"""

from .desensitizer import apply_desensitization, desensitize  # noqa: F401
from .exceptions import DesensitizationError  # noqa: F401
