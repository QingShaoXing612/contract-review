# Section 1：文件导入与预处理（importing）

## 概述

`importing` 模块是合同审查管线的入口，负责将原始合同文件（PDF/DOCX/图片）解析为统一的 `ImportResult` 数据结构，供下游所有模块消费。

**核心设计原则**：

1. **统一输出**：无论源格式是什么，输出结构一致（`full_text` + `page_map` + `meta`）
2. **offset 即生命线**：`page_map` 中的 `char_start` / `char_end` 是全文定位的唯一基准，下游所有模块依赖此 offset 进行条款定位和风险标注
3. **OCR 降级透明**：OCR 标识和置信度降权信息随 `ImportResult` 向下传导，让下游模块自行决策
4. **失败快速明确**：BLOCKING 级错误立即中止，不让脏数据流入管线

---

## 架构

```
parse_contract()                 ← 主入口（parser.py）
    │
    ├─ ext ∈ {.pdf}  ──────────→ parse_pdf()         ← PDF 解析（pdf_parser.py）
    │                               ├─ PyMuPDF 文本提取
    │                               ├─ OCR 回退（扫描页）
    │                               └─ 加密检测
    │
    ├─ ext ∈ {.docx, .doc}  ───→ parse_docx()        ← DOCX 解析（docx_parser.py）
    │                               ├─ 段落文本提取
    │                               ├─ 表格 → Markdown
    │                               └─ 分页符追踪
    │
    └─ ext ∈ {.png, .jpg, …}  ──→ ocr_image_from_bytes()  ← 图片 OCR（ocr.py）
                                    ├─ Tesseract 调用
                                    └─ GBK 编码兼容
```

---

## 子模块详解

### 1. `parser.py` — 主入口

**职责**：按扩展名分发到对应解析器，统一构建 `ImportResult`返回。

#### API

```python
def parse_contract(
    file_path: Path | str,
    *,
    stance: Stance | str = Stance.NEUTRAL,
    sign_date: str | None = None,
    perform_place: str | None = None,
    review_scenario: ReviewScenario | str = ReviewScenario.NEW,
    ocr_lang: str = "chi_sim+eng",
) -> ImportResult
```

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `file_path` | `Path \| str` | 必填 | 合同文件路径 |
| `stance` | `Stance \| str` | `NEUTRAL` | 审查立场（甲方/乙方/中立） |
| `sign_date` | `str \| None` | `None` | 合同签订日期 |
| `perform_place` | `str \| None` | `None` | 合同履行地 |
| `review_scenario` | `ReviewScenario \| str` | `NEW` | 审查场景（存量旧合同/待签新合同） |
| `ocr_lang` | `str` | `"chi_sim+eng"` | Tesseract 语言代码 |

#### 分发逻辑

```
扩展名检查（SUPPORTED_EXTENSIONS）
    → 不在列表中 → UnsupportedFormatError (BLOCKING)
    → 文件不存在 → FileNotFoundError
    → 枚举规范化（str → Stance/ReviewScenario）
    → 按扩展名分发：
        .pdf          → parse_pdf(file_path, ocr_lang=ocr_lang)
        .docx / .doc  → parse_docx(file_path)
        .png / .jpg   → ocr_image_from_bytes(data, lang=ocr_lang)
        .jpeg / .tiff → 单图片 → 单页 PageSpan
        .tif / .bmp
```

#### 支持的格式

```python
PDF_EXTENSIONS   = {".pdf"}
DOCX_EXTENSIONS  = {".docx", ".doc"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}
```

#### 返回值：`ImportResult`

```
ImportResult
├── full_text: str           # 合同全文（原始文本，未清洗）
├── page_map: list[PageSpan] # 页号 → char offset 映射
├── meta: DocumentMeta       # 合同元信息
│   ├── is_ocr: bool         # 是否包含 OCR 内容
│   ├── stance: Stance       # 审查立场
│   ├── sign_date: str|null  # 签署日期
│   ├── perform_place: str|null  # 履行地
│   └── review_scenario: ReviewScenario  # 审查场景
├── source_filename: str     # 原始文件名
└── source_format: str       # "pdf" / "docx" / "image"
```

---

### 2. `pdf_parser.py` — PDF 解析

**职责**：使用 PyMuPDF 提取 PDF 每页文本，扫描页自动回退 OCR，检测加密。

#### API

```python
def parse_pdf(
    file_path: Path,
    *,
    ocr_lang: str = "chi_sim+eng",
) -> tuple[str, list[PageSpan], bool]
```

返回 `(full_text, page_spans, is_ocr)` 三元组。

#### 处理流程

```
fitz.open(file_path)
    ├─ 异常 → "password"/"encrypted" → EncryptedPDFError (BLOCKING)
    ├─ needs_pass == True → EncryptedPDFError (BLOCKING)
    │
    └─ for 每一页：
        ├─ _page_has_extractable_text(page)
        │   ├─ True  → page.get_text("text", flags=...)
        │   └─ False → _render_page_to_image(page, dpi=300)
        │              → preprocess_for_ocr(img)
        │              → ocr_image(img, lang=ocr_lang)
        │              → ocr_pages.append(page_num)
        │              → 失败 → text = ""（单页容错）
        │
        └─ 累积 offset（页间插入 \n 分隔）
    
    → 全部页面无文本 → OCRFailureError (BLOCKING)
    → is_ocr = len(ocr_pages) > 0
    → return (full_text, page_spans, is_ocr)
```

#### 关键设计决策

| 决策 | 说明 |
|------|------|
| **DPI 300 渲染** | OCR 回退时以 300 DPI 渲染页面为 PNG，平衡识别率与性能 |
| **单页 OCR 容错** | 单个页面 OCR 失败不中止全流程，该页留空并记录日志 |
| **min_chars=10 阈值** | 少于 10 个有效字符的页面视为"无提取文本"，触发 OCR 回退 |
| **噪声过滤** | `_looks_like_text()` 滤除纯数字/标点行（页码、页眉线等） |
| **加密双重检测** | `fitz.open()` 异常捕获 + `doc.needs_pass` 属性检查 |
| **资源安全** | `try/finally` 确保 `doc.close()` 始终执行 |

#### 文本提取标志

```python
TEXT_EXTRACTION_FLAGS = (
    fitz.TEXT_PRESERVE_WHITESPACE   # 保留空白字符
    | fitz.TEXT_MEDIABOX_CLIP        # 裁剪到 mediabox 边界
)
```

#### 噪声过滤逻辑

```python
def _looks_like_text(line: str) -> bool:
    """一行文字是否像自然语言（而非页码/页眉等噪声）"""
    # 条件 1：至少 3 个字母字符（覆盖英文合同）
    # 条件 2：包含任意 CJK 字符（覆盖中文合同）
    return alpha >= 3 or any('\u4e00' <= c <= '\u9fff' for c in line)
```

---

### 3. `docx_parser.py` — DOCX 解析

**职责**：使用 python-docx 逐段落/表格提取文本，表格转为 Markdown，追踪显式分页符。

#### API

```python
def parse_docx(file_path: Path) -> tuple[str, list[PageSpan], bool]
```

`is_ocr` 固定返回 `False`（DOCX 永不触发 OCR）。

#### 处理流程

```
Document(file_path)
    → 遍历 <body> 子元素（按文档顺序）：
        ├─ <w:p>  → _extract_paragraph_text(child)
        │            ├─ 收集 <w:t> (text run)
        │            ├─ <w:br> → \n
        │            └─ <w:tab> → \t
        │
        │   检测分页符：_has_page_break(child)
        │        → XPATH: .//w:br[@w:type='page']
        │        → 收尾当前页，开启新页
        │
        ├─ <w:tbl> → _build_table_markdown(table)
        │             → 表头行 → 分隔行 → 数据行
        │             → 单元格文本用空格拼接多段落
        │
        └─ (其他) → 忽略
    
    → 收尾最后一页
    → return (full_text, page_spans, False)
```

#### 表格 → Markdown 转换

docx 中的表格被转换为标准 Markdown 表格格式，保留表头与数据行的语义：

```markdown
| 项目 | 金额 | 备注 |
| --- | --- | --- |
| 月租金 | 5,000元 | 每季度首月5日前支付 |
| 押金 | 10,000元 | 退租时无息退还 |
```

#### 分页符检测

通过 XML 层面查询 `<w:br w:type="page"/>` 元素来检测微软 Word 显式分页符：

```python
XPATH_PAGE_BREAK = f".//{qn('w:br')}[@{qn('w:type')}='page']"
```

**注意**：DOCX 格式不保存渲染后的物理页码，页码映射为近似值，不应依赖其做像素级精确定位。

---

### 4. `ocr.py` — OCR 模块

**职责**：封装 Tesseract OCR，处理 Windows GBK 编码兼容，提供预处理能力。

#### API

```python
DEFAULT_OCR_LANG = "chi_sim+eng"

def preprocess_for_ocr(image: Image.Image) -> Image.Image
def ocr_image(image: Image.Image, *, lang: str = DEFAULT_OCR_LANG) -> str
def ocr_image_from_bytes(data: bytes, *, lang: str = DEFAULT_OCR_LANG) -> str
```

#### 预处理管线

```
PIL Image (RGBA/彩色)
    → RGBA → RGB（如有 alpha 通道）
    → 灰度化（mode "L"）
    → Tesseract OCR
```

#### Tesseract 运行时配置

模块加载时自动执行 `_configure_tesseract()`：

```
1. TESSDATA_PREFIX 已设置 → 跳过
2. tesseract.exe 在 C:\Program Files\Tesseract-OCR\ → 配置路径
3. 搜索 tessdata 目录：
   a. ~/tessdata/
   b. C:\Program Files\Tesseract-OCR\tessdata\
   → 找到 eng.traineddata → 设置 TESSDATA_PREFIX
```

#### Windows GBK 编码兼容

Windows 上 Tesseract 的 stderr 输出为 GBK 编码，pytesseract 默认以 UTF-8 解码会触发 `UnicodeDecodeError`。`ocr_image()` 捕获此异常后自动切换为 subprocess 直接调用：

```
pytesseract.image_to_string()
    → UnicodeDecodeError
    → _ocr_via_subprocess()
        → subprocess.run([tesseract, img, output, -l, lang])
        → 读取输出文件
        → 清理临时文件
```

#### 异常处理

| 异常 | 处理方式 |
|------|----------|
| `TesseractNotFoundError` | 提示安装 Tesseract 及中文语言包 |
| `UnicodeDecodeError` | 自动回退 subprocess 调用 |
| `TesseractError` (非零退出码) | 解析退出码并提示可能原因 |
| 其他 | 记录完整 traceback 并重新抛出 |

---

### 5. `exceptions.py` — 异常体系

**职责**：统一的合同导入异常层次结构，每个异常携带 `error_level`、面向用户的 `detail` 和排查 `hint`。

#### 继承层次

```
Exception
  └── ParseError                    ← 基类
        ├── EncryptedPDFError       ← PDF 加密（BLOCKING）
        ├── OCRFailureError         ← OCR 全部失败（BLOCKING）
        └── UnsupportedFormatError  ← 不支持格式（BLOCKING）
```

#### ParseError 基类属性

| 属性 | 类型 | 说明 |
|------|------|------|
| `error_level` | `ErrorLevel` | 对标 Section 13.1 的错误分级 |
| `detail` | `str` | 面向用户的中文错误详情 |
| `hint` | `str` | 中文排查建议 |

#### ErrorLevel 枚举

| 值 | 含义 | 管线行为 |
|------|------|----------|
| `BLOCKING` | 致命错误 | 立即中止，不进入下游 |
| `DEGRADED` | 降级可用 | 继续执行但置信度降权 |
| `WARNING` | 提示 | 记录日志，不影响流程 |

#### 各异常详情

```python
EncryptedPDFError("/path/to/contract.pdf")
# → detail: "PDF 文件已加密，无法打开: /path/to/contract.pdf"
# → hint:   "请提供文档密码或解除 PDF 保护后重新上传"

OCRFailureError("/path/to/scan.pdf")
# → detail: "OCR 识别失败，无法从文件中提取文本: /path/to/scan.pdf"
# → hint:   "请上传文字版 PDF 或 Word 文档，确保文件清晰可读"

UnsupportedFormatError(".txt")
# → detail: "不支持的文件格式: .txt"
# → hint:   "请上传 PDF、DOCX 或图片格式（PNG/JPG/TIFF）的合同文件"
```

---

## 数据流

```
┌──────────────────────────────────────────────────────────┐
│                      parse_contract()                     │
│                                                          │
│  输入                      │  处理               │  输出  │
│  ──────────────────────    │  ──────             │  ────  │
│  file_path: Path           │  格式校验             │        │
│  stance: Stance            │  → 枚举规范化        │        │
│  sign_date: str|None       │  → 按 ext 分发：    │        │
│  perform_place: str|None   │    PDF → parse_pdf   │ ImportResult
│  review_scenario: Scenario │    DOCX → parse_docx │  │
│  ocr_lang: str             │    IMG → OCR         │  │
│                            │  → 构建 DocumentMeta │  │
│                            │  → 组装 ImportResult │  │
└──────────────────────────────────────────────────────────┘

parse_pdf()                         parse_docx()
─────────────────                   ─────────────────
fitx.open()                         Document()
→ 加密检测                           → 遍历 body 子元素
→ for 每页:                            → <w:p> → 段落文本
    ├─ 文本提取 → get_text()           → <w:tbl> → Markdown 表格
    └─ OCR回退 → ocr_image()           → 分页符 → 新页
→ offset 累积                        → offset 累积
→ return (text, pages, is_ocr)       → return (text, pages, False)
```

---

## 下游依赖

`ImportResult` 是后续所有管线段落的唯一输入格式：

| 下游模块 | 依赖字段 | 用途 |
|----------|----------|------|
| `classification/` (Section 2) | `full_text`, `meta` | 合同分类与元信息抽取 |
| `desensitization/` (Section 3) | `full_text` | 基于 offset 的实体识别与脱敏 |
| `chunking/` (Section 4) | `full_text`, `page_map` | 条款切块与页码绑定 |
| `compliance/` (Section 7) | `full_text`, `meta.is_ocr` | 合规检查 + OCR 置信度降权 |
| `reporting/` (Section 9) | `page_map` | 报告中标注风险所在页码 |

---

## 测试覆盖

测试文件：`tests/test_importing.py`（383 行），32 passed / 1 skipped

| 维度 | 测试类 | 数量 | 覆盖场景 |
|------|--------|------|----------|
| DOCX 功能 | `TestParseDocx` | 7 | 全文提取、页码、表格、分页符、空文档、非法文件 |
| DOCX offset | `TestParseDocxOffsets` | 2 | span 非重叠、切片可复现 |
| PDF 功能 | `TestParsePdf` + `TestParsePdfDirect` | 4 | 文本提取、多页、offset 覆盖、加密检测 |
| 图片 OCR | `TestParseImage` | 3 | OCR flag、单页映射、无 Tesseract 降级 |
| 主入口 | `TestParseContractEntry` | 6 | 元数据填充、默认值、一致性 |
| 错误路径 | `TestErrorPaths` | 5 | 格式不支持、文件不存在、加密 PDF、异常继承 |
| 异常属性 | `TestExceptionAttributes` | 4 | error_level / detail / hint |
| 模块配置 | `TestModuleConfig` | 2 | 扩展名白名单 |

---

## 限制与注意事项

| 项目 | 说明 |
|------|------|
| **DOCX 页码精度** | 基于显式分页符推断，非渲染页码，多栏/浮动元素可能偏移 |
| **PDF 扫描件质量** | OCR 识别率依赖原始扫描质量（建议 ≥300 DPI） |
| **Tesseract 是可选依赖** | 未安装时图片导入抛出 `OCRFailureError`，PDF 扫描页回退失败该页为空 |
| **编码兼容** | Windows GBK 编码通过 subprocess fallback 处理，跨平台无差异 |
| **大文件** | 全文加载到内存，超大合同（>100MB）可能 OOM——后续可按 Section 4 切块时改为流式 |
| **.doc 格式** | 列出但未实现解析器（`DOCX_EXTENSIONS` 包含 `.doc`），实际 .doc 文件会触发 python-docx 的异常 → `UnsupportedFormatError` |
