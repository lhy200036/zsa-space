# -*- coding: utf-8 -*-
"""多格式非破坏性解析器（支持 PDF/Word/PPT/Excel 文本提取 + 图片真实尺寸/AI元数据读取）"""

import os
import re
import hashlib
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from thumbnail_service import extract_image_metadata, IMAGE_EXTS
from date_audit import is_system_junk

try:
    import fitz
except ImportError:
    fitz = None

try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import openpyxl
except ImportError:
    openpyxl = None

TEXTURE_DIR_NAMES = {
    "maps", "textures", "texture", "贴图", "材质贴图", "材质", "tex",
    "3d66", "liuyunku", "jianyingpro drafts", "auto-save",
    "__pycache__", ".git", "node_modules", ".thumb_cache",
}
DESIGN_BINARY_EXTS = {".max", ".skp", ".dwg", ".dxf", ".psd", ".ai", ".cdr", ".rvt", ".ls8", ".ls10"}
PREVIEW_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
THUMB_CAPABLE_EXTS = IMAGE_EXTS | {".pdf", ".pptx", ".docx"}


def fast_file_fingerprint(filepath: str, size: int) -> str:
    if size == 0:
        return "empty_0"
    h = hashlib.sha1()
    h.update(str(size).encode("utf-8"))
    try:
        with open(filepath, "rb") as f:
            h.update(f.read(65536))
            if size > 131072:
                f.seek(max(0, size - 65536))
                h.update(f.read(65536))
    except OSError:
        return f"unreadable_{filepath}"
    return h.hexdigest()[:16]


def _extract_docx_text(filepath: str, max_chars: int = 2500) -> str:
    texts = []
    with zipfile.ZipFile(filepath, "r") as z:
        if "word/document.xml" in z.namelist():
            root = ET.fromstring(z.read("word/document.xml"))
            for elem in root.iter():
                if elem.tag.endswith("}t") and elem.text:
                    texts.append(elem.text)
                    if sum(len(t) for t in texts) >= max_chars:
                        break
    return " ".join(texts)[:max_chars]


def _extract_pptx_text(filepath: str, max_chars: int = 2500) -> str:
    texts = []
    with zipfile.ZipFile(filepath, "r") as z:
        slide_files = sorted(n for n in z.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))[:15]
        for sf in slide_files:
            root = ET.fromstring(z.read(sf))
            slide_txt = [elem.text.strip() for elem in root.iter() if elem.tag.endswith("}t") and elem.text and elem.text.strip()]
            if slide_txt:
                texts.append(" ".join(slide_txt))
            if sum(len(t) for t in texts) >= max_chars:
                break
    return " | ".join(texts)[:max_chars]


def _extract_xlsx_text(filepath: str, max_chars: int = 2500) -> str:
    if not openpyxl:
        return ""
    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    parts = ["工作表:" + ",".join(wb.sheetnames)]
    for name in wb.sheetnames[:4]:
        ws = wb[name]
        for row in ws.iter_rows(max_row=25, max_col=12, values_only=True):
            vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
            if vals:
                parts.append(" | ".join(vals))
            if sum(len(p) for p in parts) >= max_chars:
                break
    wb.close()
    return "\n".join(parts)[:max_chars]


def _extract_pdf_text(filepath: str, max_chars: int = 2500):
    if fitz:
        doc = fitz.open(filepath)
        page_count = len(doc)
        texts = [doc[i].get_text("text").strip() for i in range(min(page_count, 6))]
        doc.close()
        joined = "\n".join(t for t in texts if t)[:max_chars]
        is_scanned = page_count > 0 and len(re.sub(r"\s+", "", joined)) < 15
        return joined, is_scanned
    if pypdf:
        reader = pypdf.PdfReader(filepath)
        page_count = len(reader.pages)
        texts = [(reader.pages[i].extract_text() or "").strip() for i in range(min(page_count, 6))]
        joined = "\n".join(t for t in texts if t)[:max_chars]
        is_scanned = page_count > 0 and len(re.sub(r"\s+", "", joined)) < 15
        return joined, is_scanned
    return "", False


def extract_file_info(filepath: str, root_dir: str, sibling_exts: set) -> dict:
    stat = os.stat(filepath)
    ext = os.path.splitext(filepath)[1].lower()
    rel_path = os.path.relpath(filepath, root_dir)
    parent_rel = os.path.dirname(rel_path).replace("\\", "/")
    root_folder_name = os.path.basename(os.path.abspath(root_dir))
    mtime_dt = datetime.fromtimestamp(stat.st_mtime)
    snippet = ""
    is_scanned_pdf = False
    img_meta = {}

    try:
        if ext in IMAGE_EXTS:
            img_meta = extract_image_metadata(filepath)
            if img_meta.get("width"):
                snippet = f"分辨率 {img_meta['width']}×{img_meta['height']} ({img_meta['orientation']})"
                if img_meta.get("ai_meta"):
                    snippet += f" | 内嵌参数: {img_meta['ai_meta'][:180]}"
        elif ext in {".txt", ".md", ".csv", ".json"}:
            for enc in ("utf-8", "gbk", "utf-16"):
                try:
                    with open(filepath, "r", encoding=enc) as f:
                        snippet = f.read(2500)
                    break
                except UnicodeDecodeError:
                    continue
        elif ext == ".docx":
            snippet = _extract_docx_text(filepath)
        elif ext == ".pptx":
            snippet = _extract_pptx_text(filepath)
        elif ext == ".xlsx":
            snippet = _extract_xlsx_text(filepath)
        elif ext == ".pdf":
            snippet, is_scanned_pdf = _extract_pdf_text(filepath)
    except Exception as e:
        snippet = f"[解析提示: {type(e).__name__}]"

    is_design_source = ext in DESIGN_BINARY_EXTS
    has_companion_preview = bool(sibling_exts & PREVIEW_EXTS) if is_design_source else True

    return {
        "filename": os.path.basename(filepath),
        "ext": ext or "(无后缀)",
        "abs_path": os.path.abspath(filepath),
        "rel_path": rel_path.replace("\\", "/"),
        "parent_folder": parent_rel or root_folder_name,
        "root_folder_name": root_folder_name,
        "size_bytes": stat.st_size,
        "mtime_year": mtime_dt.year,
        "mtime_str": mtime_dt.strftime("%Y-%m-%d"),
        "fingerprint": fast_file_fingerprint(filepath, stat.st_size),
        "snippet": re.sub(r"\s+", " ", snippet).strip()[:600],
        "raw_text": snippet,
        "img_meta": img_meta,
        "has_thumb": ext in THUMB_CAPABLE_EXTS or any(
            os.path.isfile(os.path.splitext(filepath)[0] + p) for p in (".jpg", ".jpeg", ".png", ".webp")
        ),
        "is_scanned_pdf": is_scanned_pdf,
        "is_design_source": is_design_source,
        "has_companion_preview": has_companion_preview,
    }


def fast_bridge_entry(filepath: str, stat, root_dir: str, root_folder_name: str,
                      sibling_exts: set, sibling_preview_stems: set) -> dict:
    """极速桥梁索引器：零文件内容读取（不打开图片/ZIP/PDF/不哈希），纯靠系统目录元信息每秒建桥万级文件"""
    fn = os.path.basename(filepath)
    stem, ext_raw = os.path.splitext(fn)
    ext = ext_raw.lower()
    rel_path = os.path.relpath(filepath, root_dir).replace("\\", "/")
    parent_rel = os.path.dirname(rel_path)
    mtime_dt = datetime.fromtimestamp(stat.st_mtime)
    is_design_source = ext in DESIGN_BINARY_EXTS
    has_companion_preview = bool(sibling_exts & PREVIEW_EXTS) if is_design_source else True
    fp = f"m_{stat.st_size:x}_{int(stat.st_mtime):x}"
    return {
        "filename": fn,
        "ext": ext or "(无后缀)",
        "abs_path": os.path.abspath(filepath),
        "rel_path": rel_path,
        "parent_folder": parent_rel or root_folder_name,
        "root_folder_name": root_folder_name,
        "size_bytes": stat.st_size,
        "mtime_year": mtime_dt.year,
        "mtime_str": mtime_dt.strftime("%Y-%m-%d"),
        "fingerprint": fp,
        "snippet": "",
        "raw_text": "",
        "img_meta": {},
        "has_thumb": (ext in THUMB_CAPABLE_EXTS) or (stem.lower() in sibling_preview_stems),
        "is_scanned_pdf": False,
        "is_design_source": is_design_source,
        "has_companion_preview": has_companion_preview,
    }


def scan_directory_files(root_dir: str):
    collected = []
    skipped_texture_files = 0
    for dirpath, dirnames, filenames in os.walk(root_dir):
        kept_dirs = []
        for d in dirnames:
            if is_system_junk(d, is_dir=True):
                continue
            if d.lower() in TEXTURE_DIR_NAMES:
                tex_root = os.path.join(dirpath, d)
                for _, _, tfiles in os.walk(tex_root):
                    skipped_texture_files += len(tfiles)
            else:
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        filenames = [fn for fn in filenames if not is_system_junk(fn, is_dir=False)]
        sibling_exts = {os.path.splitext(fn)[1].lower() for fn in filenames}
        for fn in filenames:
            full_p = os.path.join(dirpath, fn)
            try:
                collected.append(extract_file_info(full_p, root_dir, sibling_exts))
            except OSError:
                continue
    return collected, skipped_texture_files
