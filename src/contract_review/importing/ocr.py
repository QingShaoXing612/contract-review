"""OCR 模块 — 处理扫描件和图片（Section 1）。

对 PDF 中无提取文本的页面或用户直接上传的图片执行 OCR 识别。
依赖系统安装 Tesseract OCR（含中文语言包 chi_sim）。
"""

from __future__ import annotations

import logging
import os
from io import BytesIO
from pathlib import Path

from PIL import Image

logger = logging.getLogger(__name__)

# 默认 OCR 语言：简体中文 + 英文（合同常见的双语场景）
DEFAULT_OCR_LANG = "chi_sim+eng"

# ── Tesseract 运行时配置 ────────────────────────────────────────────────────
# 在模块首次加载时探测并配置 Tesseract 路径


def _configure_tesseract() -> None:
    """探测 Tesseract 安装路径并配置 pytesseract。

    搜索优先级：
        1. TESSDATA_PREFIX 环境变量（已设置则跳过）
        2. 用户 tessdata 目录 (~/tessdata)
        3. Windows 默认安装路径 (C:\\Program Files\\Tesseract-OCR)
    """
    try:
        import pytesseract
    except ImportError:
        return

    # 设置 tesseract.exe 路径
    tesseract_exe = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
    if tesseract_exe.exists():
        pytesseract.pytesseract.tesseract_cmd = str(tesseract_exe)
        logger.debug("tesseract_cmd → %s", tesseract_exe)

    # 设置 tessdata 目录（如果 TESSDATA_PREFIX 未显式配置）
    if os.environ.get("TESSDATA_PREFIX"):
        return

    candidates = [
        Path.home() / "tessdata",
        Path("C:/Program Files/Tesseract-OCR/tessdata"),
    ]

    for cand in candidates:
        if (cand / "eng.traineddata").exists():
            # TESSDATA_PREFIX 必须指向 tessdata 目录自身（非父目录）
            os.environ["TESSDATA_PREFIX"] = str(cand) + os.sep
            logger.debug("TESSDATA_PREFIX → %s", cand)
            return


_configure_tesseract()


def preprocess_for_ocr(image: Image.Image) -> Image.Image:
    """OCR 预处理：灰度化，提升扫描件识别率。

    Args:
        image: PIL Image 对象（可能为彩色/ RGBA 等）

    Returns:
        灰度化后的 Image
    """
    if image.mode == "RGBA":
        image = image.convert("RGB")
    return image.convert("L")


def ocr_image(image: Image.Image, *, lang: str = DEFAULT_OCR_LANG) -> str:
    """对单张 PIL Image 执行 OCR，返回识别文本。

    Args:
        image: 预处理后的 PIL Image
        lang: Tesseract 语言代码，默认 chi_sim+eng

    Returns:
        识别出的文本（首尾去空白）

    Raises:
        RuntimeError: Tesseract 不可用或识别失败
    """

    import pytesseract

    try:
        text = pytesseract.image_to_string(image, lang=lang)
        return text.strip()
    except pytesseract.TesseractNotFoundError:
        logger.error("Tesseract OCR 未安装或不在 PATH 中")
        raise RuntimeError(
            "Tesseract OCR 未安装。请安装 Tesseract 并添加中文语言包 (chi_sim)。"
            " 下载: https://github.com/UB-Mannheim/tesseract/wiki"
        ) from None
    except UnicodeDecodeError:
        # Windows 上 Tesseract 的 stderr 输出为 GBK 编码，
        # pytesseract 尝试以 UTF-8 解码会触发 UnicodeDecodeError。
        # 此时通过 subprocess 直接调用，绕过 pytesseract 的错误处理。
        logger.debug("pytesseract encoding fallback — using subprocess directly")
        return _ocr_via_subprocess(image, lang=lang)
    except pytesseract.TesseractError as exc:
        # Tesseract 返回非零退出码——解析具体原因
        logger.error("Tesseract 执行失败: status=%s", exc.status)
        raise RuntimeError(
            f"OCR 识别失败（退出码 {exc.status}）。请确认 Tesseract 已安装且语言包完整。"
        ) from exc
    except Exception:
        logger.exception("OCR 识别过程异常")
        raise


def _ocr_via_subprocess(image: Image.Image, *, lang: str) -> str:
    """绕过 pytesseract，直接通过 subprocess 调用 Tesseract。

    用于解决 Windows 上 pytesseract 对 Tesseract GBK stderr 的
    UTF-8 解码错误（UnicodeDecodeError）。
    """
    import subprocess
    import tempfile

    import pytesseract

    tesseract_exe = pytesseract.pytesseract.tesseract_cmd
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as img_f:
        image.save(img_f, format="PNG")
        img_path = img_f.name
    out_base = img_path + "_out"

    try:
        proc = subprocess.run(
            [tesseract_exe, img_path, out_base, "-l", lang],
            capture_output=True,
            timeout=30,
        )
        if proc.returncode != 0:
            # 尝试 GBK 解码 stderr 以获取可读错误信息
            try:
                err = proc.stderr.decode("gbk", errors="replace")
            except Exception:
                err = proc.stderr.decode("utf-8", errors="replace")
            raise RuntimeError(f"Tesseract 失败 (rc={proc.returncode}): {err.strip()}")

        out_file = out_base + ".txt"
        try:
            with open(out_file, encoding="utf-8") as f:
                return f.read().strip()
        except FileNotFoundError:
            return ""
    finally:
        # 清理临时文件
        from pathlib import Path
        Path(img_path).unlink(missing_ok=True)
        for sfx in (".txt", ".pdf", ".hocr", ".box"):
            p = Path(out_base + sfx)
            p.unlink(missing_ok=True)


def ocr_image_from_bytes(data: bytes, *, lang: str = DEFAULT_OCR_LANG) -> str:
    """从字节流读取图片并执行 OCR。

    Args:
        data: 图片字节数据（PNG/JPEG 等）
        lang: Tesseract 语言代码

    Returns:
        识别出的文本
    """
    image = Image.open(BytesIO(data))
    processed = preprocess_for_ocr(image)
    return ocr_image(processed, lang=lang)
