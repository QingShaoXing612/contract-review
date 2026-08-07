"""合同切块模块（Section 4）。

将合同全文按五级编号体系切分为最小完整条款单元，
支持动态主层判定 + 条款类别预标注。
"""

from .chunker import chunk_contract, pre_classify_clause_category  # noqa: F401
from .exceptions import ChunkingError  # noqa: F401
