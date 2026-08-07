# **基于RAG与**Multi-Agent**的合同合规审查系统**

全流程自动化合同审查系统——基于 Python 的确定性规则引擎 + LLM 双轨校验管线。

**327 项测试 · 100 条知识库法条 · 14 个处理阶段 · Milvus 语义检索 · DeepSeek 增强**

## 核心能力

| 能力 | 实现方式 |
|------|----------|
| 文档解析 | PDF（PyMuPDF）/ DOCX（python-docx）/ 图片（Tesseract OCR） |
| 合同分类 | 12 种合同类型 · 正则快速路径 + LLM 兜底 |
| 信息脱敏 | 8 类 PII（身份证/手机/银行账号/USCC/地址/邮箱……） |
| 条款切分 | 五级编号体系（章/条/款/项/目）+ 条款预分类 |
| 合规审查 | 15 条 YAML 规则 + 必备条款检查 · 0 幻觉 |
| **LLM 双轨** | DeepSeek 法律审查 + 防幻觉校验 + 规则/LLM 冲突检测 |
| 语义检索 | Milvus 向量库 + BGE-small-zh embedding · 100 条法条 |
| 一致性分析 | 金额/日期/主体跨条款冲突检测 |
| 风险报告 | 加权扣分制（致命 -30 / 高风险 -10 / 提示 -2） |

## 快速开始

### 环境要求

- Python 3.12+
- [uv](https://github.com/astral-sh/uv) 包管理器
- Tesseract OCR 5.x（可选，仅扫描件需要）
- Milvus 2.4+（可选，启用向量检索需要）

### 安装

```bash
git clone <repo-url>
cd "Contract review"

# 安装依赖
uv sync

# （可选）安装 OCR 支持
# Windows: 安装 Tesseract 5.4.0 + chi_sim 语言包
# Linux: apt install tesseract-ocr tesseract-ocr-chi-sim
```

### 最小化运行

```bash
# 基本审查（确定性规则引擎）
python main.py contract.docx

# 指定审查立场
python main.py contract.docx --stance 乙方

# 启用 LLM 增强（需要 API key）
export DEEPSEEK_API_KEY=sk-xxxxxxxx
python main.py contract.docx --llm

# JSON 输出到文件
python main.py contract.pdf -o report.json -f json

# 严格模式（评分 < 50 时退出码非零）
python main.py contract.docx --strict
```

### 输出示例

```
============================================================
  合同审查报告
============================================================

【合同信息】
  文件名称：sample_lease.docx
  合同类型：房屋租赁合同（置信度 95%）
  当事方：张三 / 李四
  合同金额：180,000.00 元

【综合评分】55 / 100  较差 🟠
  致命问题 1 项；高风险问题 2 项；需人工复核 3 项

【审查发现】共 3 项
  🔴 致命（1 项）：
    1. [第二条] 租赁期限超过二十年
       原因：租期为22年，超过法定上限
       建议：修改为不超过20年

  🟠 高风险（1 项）：
    2. [第三条] 押金比例超标
       原因：押金（10,000元）超过月租金（5,000元）的200%

  🟡 提示（1 项）：
    3. [第八条] 违约金条款可优化
       建议：补充迟延履行违约金的具体计算方式

============================================================
  审查完成
============================================================
```

## 架构

```
contract.pdf / contract.docx
        │
        ▼
  ┌─────────────┐
  │ S1  文件导入  │ PyMuPDF / python-docx / Tesseract OCR
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │ S2  分类抽取  │ 12 种合同类型 · 正则 + LLM 兜底
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │ S3  信息脱敏  │ 8 类 PII · 视图层非破坏性
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │ S4  合同切块  │ 五级编号 · 类别预标注
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │ S5  条款解析  │ 交叉验证（5 条规则）+ LLM 结构化抽取
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │ S6  知识检索  │ Milvus 向量库 · 100 条法条
  └──────┬──────┘
         ▼
  ┌─────────────────────────────────────┐
  │ S7  合规审查（双轨）                    │
  │  ├── 确定性规则引擎（15 YAML + 必备条款） │
  │  ├── LLM 审查（DeepSeek API）          │
  │  ├── 防幻觉校验（Milvus 法条交叉验证）     │
  │  └── 冲突检测（规则 vs LLM 结论对比）     │
  └──────┬──────────────────────────────┘
         ▼
  ┌─────────────┐
  │ S8  全局一致  │ 金额 / 日期 / 主体冲突
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │ S9  报告生成  │ 加权扣分 · 文本 / JSON
  └─────────────┘
```

## 配置

### 环境变量

| 变量 | 说明 | 必填 |
|------|------|------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | 启用 LLM 时 |
| `DEEPSEEK_BASE_URL` | API 端点（默认 `https://api.deepseek.com`） | 否 |
| `DEEPSEEK_MODEL` | 模型名称（默认 `deepseek-chat`） | 否 |
| `TESSDATA_PREFIX` | Tesseract 语言包路径 | 使用 OCR 时 |

### Milvus 连接

Milvus 连接地址硬编码在 `MilvusConfig` 中（`192.168.88.100:19530`），如需修改：

```python
from contract_review.retrieval.milvus_store import MilvusConfig, MilvusStore

store = MilvusStore(MilvusConfig(host="your-host", port=19530))
```

## Python API

```python
from contract_review.orchestration import run_pipeline
from contract_review.core.models import Stance

# 基础调用
result = run_pipeline("contract.pdf")
print(f"评分: {result['report'].score}/100")
print(f"发现: {len(result['findings'])} 项")

# 启用 LLM 双轨
result = run_pipeline(
    "contract.docx",
    stance=Stance.PARTY_A,  # 甲方立场
    use_llm=True,            # 启用 DeepSeek 审查
)

# 查看双轨结果
cr = result["conflict_report"]
print(f"规则独有={cr.rule_only} LLM独有={cr.llm_only} 矛盾={cr.contradictions}")
```

### 单独调用各模块

```python
# 文件导入
from contract_review.importing import parse_contract
ir = parse_contract("contract.pdf")

# 合同分类
from contract_review.classification import classify_contract
cm = classify_contract(ir)

# 语义检索
from contract_review.retrieval import search
result = search("竞业限制期限", contract_type="劳动合同")
for e in result.entries:
    print(f"{e.source} {e.article_no}: {e.text[:60]}")

# LLM 合规审查
from contract_review.compliance import run_llm_review, check_hallucination
llm_findings = run_llm_review(clauses, contract_meta=cm, stance=Stance.PARTY_A)
verified = check_hallucination(llm_findings)
```

## 支持的合同类型

房屋租赁 · 劳动合同 · 买卖合同 · 采购合同 · 服务合同 · 技术开发合同 · 保密协议 · 借款合同 · 担保合同 · 合作协议 · 股权转让 · 建设工程

## 知识库

Milvus Collection `legal_knowledge` 包含 100 条中国法律条文：

| 法律来源 | 条目数 | 覆盖范围 |
|----------|--------|----------|
| 民法典 · 合同编通则 | 40+ | 合同订立/效力/履行/变更/解除/违约 |
| 民法典 · 买卖合同 | 10 | 交付/风险/瑕疵担保/检验 |
| 民法典 · 租赁合同 | 13 | 租期上限/转租/维修/优先购买 |
| 民法典 · 借款合同 | 5 | 利率/逾期/预先扣除 |
| 民法典 · 保证合同 | 6 | 一般保证/连带/保证期间 |
| 民法典 · 服务/技术 | 6 | 承揽/委托开发/IP 归属 |
| 劳动合同法 | 18 | 试用期/竞业限制/解除/补偿 |
| 担保制度解释 | 2 | 保证方式认定/期间约定 |

初次启动时自动将种子数据导入 Milvus。Milvus 不可用时自动回退到内存关键词检索。

## 测试

```bash
# 全部测试
pytest tests/ -v

# 特定模块
pytest tests/test_compliance.py -v
pytest tests/test_retrieval.py -v

# 真实合同验收
pytest tests/test_real_contracts.py -v

# LLM 双轨（需要 DEEPSEEK_API_KEY）
pytest tests/test_llm_review.py -v
```

| 测试文件 | 数量 | 覆盖 |
|----------|------|------|
| `test_importing.py` | 32 | 文档解析 |
| `test_classification.py` | 37 | 合同分类 |
| `test_desensitization.py` | 27 | 信息脱敏 |
| `test_chunking.py` | 33 | 条款切分 |
| `test_parsing.py` | 24 | 条款解析 |
| `test_retrieval.py` | 19 | 知识检索 |
| `test_compliance.py` | 20 | 规则引擎 |
| `test_consistency.py` | 9 | 一致性分析 |
| `test_e2e.py` | 24 | 端到端 |
| `test_rule_loader.py` | 10 | YAML 加载 |
| `test_llm.py` | 22 | LLM 接入 |
| `test_llm_review.py` | 19 | LLM 双轨 |
| `test_real_contracts.py` | 51 | 真实合同 |
| **总计** | **327** | **14 模块** |

## 项目结构

```
Contract review/
├── main.py                          # CLI 入口
├── pyproject.toml                   # 依赖与配置
├── src/contract_review/
│   ├── core/                        # S0  数据模型 · 置信度
│   ├── importing/                   # S1  文件导入
│   ├── classification/              # S2  合同分类
│   ├── desensitization/             # S3  信息脱敏
│   ├── chunking/                    # S4  合同切块
│   ├── parsing/                     # S5  条款解析
│   ├── retrieval/                   # S6  知识检索 · Milvus
│   ├── compliance/                  # S7  合规审查 · LLM 双轨
│   ├── consistency/                 # S8  全局一致性
│   ├── reporting/                   # S9  报告生成
│   ├── learning/                    # S10 反馈闭环
│   ├── evaluation/                  # S11 评测体系
│   ├── orchestration/               # S12 管线编排
│   ├── errors/                      # S13 错误处理
│   └── llm/                         # LLM 接入层
├── tests/                           # 327 项测试
├── rules/                           # YAML 规则配置（15 条）
└── docs/                            # 项目说明文档
```

## 荣誉

本系统遵循"确定性优先 + LLM 增强"的设计原则。核心合规检查全部由规则引擎完成——0 幻觉，可审计，可解释。LLM 作为补充审查维度，其输出经过防幻觉校验（Milvus 法条交叉验证）和双轨冲突检测（与确定性规则结论对比）后才纳入报告。

---

*合同审查 AI Agent · 327 tests · 100 legal articles · Zero-regression verified*
