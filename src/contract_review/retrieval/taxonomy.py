"""合同类型→知识库分区映射（Section 6.3）。

v2 修正：保密协议统一归入劳动人事类，商业 NDA 归入商业合作类。
"""

from __future__ import annotations

# 合同类型（Section 2）→ 知识库分区（一级大类）
CONTRACT_TYPE_TO_PARTITION: dict[str, str] = {
    "劳动合同": "劳动人事类",
    "保密协议": "劳动人事类",
    "房屋租赁合同": "租赁类",
    "买卖合同": "买卖交易类",
    "采购合同": "买卖交易类",
    "服务合同": "服务类",
    "技术开发合同": "服务类",
    "承揽合同": "服务类",
    "借款合同": "借贷担保类",
    "担保合同": "借贷担保类",
    "合作协议": "商业合作类",
    "股权转让协议": "股权投资类",
    "建设工程合同": "服务类",
    "通用合同": "通用",
}

# 通用法律条文（通用库，不分区）
GENERAL_LAW_PARTITION = "通用"

# 知识库分区列表（Milvus partition key）
PARTITIONS: list[str] = [
    "劳动人事类", "买卖交易类", "服务类", "租赁类",
    "借贷担保类", "知识产权类", "股权投资类", "商业合作类",
    "通用",
]


def get_partition(contract_type: str) -> str:
    """根据合同类型获取知识库分区。"""
    return CONTRACT_TYPE_TO_PARTITION.get(contract_type, "通用")
