"""条款解析与交叉验证（Section 5）。

提供 parse_clauses() 结构化抽取（LLM 预留）和 validate_clauses() 交叉验证（规则引擎）。
"""

from .cross_validator import cross_validate  # noqa: F401
from .exceptions import ParsingError  # noqa: F401
from .parser import parse_clauses, validate_clauses  # noqa: F401
