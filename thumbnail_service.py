# -*- coding: utf-8 -*-
"""真实缩略图与文档封面提取引擎（支持 PNG/JPG/WEBP/GIF、PDF首页渲染、PPTX封面提取与合成、DOCX首图提取）"""

import io
import os
import re
import threading
import warnings
import zipfile
import xml.etree.ElementTree as ET

try:
    from PIL import Image, ImageOps, ImageDraw, ImageFont

    # A0 扫描图 / 航拍全景动辄 1~3 亿像素，Pillow 默认 8900 万像素就告警、1.78 亿直接抛错。
    # 本工具只处理本机自有档案（非外部上传），因此把上限放宽到 10 亿像素；
    # 真正防打爆内存靠的是下面的 draft 降采样 + 300MB 体积上限 + 解码串行化。
    Image.MAX_IMAGE_PIXELS = 1_000_000_000
    # 抑制 "DecompressionBombWarning: ... DOS attack" 这类吓人但无害的告警，避免污染启动窗口
    warnings.filterwarnings("ignore", category=Image.DecompressionBombWarning)
except ImportError:
    Image = None

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

# iPhone 默认拍 HEIC：装了 pillow-heif 就能出封面；没装则只是这类文件没有缩略图，不影响入库与打标
HEIF_READY = False
try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_READY = True
except Exception:
    HEIF_READY = False

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
if HEIF_READY:
    IMAGE_EXTS |= {".heic", ".heif"}
from runtime_paths import THUMB_CACHE_DIR

# 大图解码是内存密集型操作，串行化避免多线程同时解几张 1 亿像素图把内存打爆
_THUMB_LOCK = threading.Lock()
# 超过该体积的图片直接放弃做缩略图（宁可没有封面，也不把服务拖死）
MAX_THUMB_SOURCE_BYTES = 300 * 1024 * 1024


def _load_cn_font(size: int):
    for fp in (
        r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ):
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def extract_image_metadata(filepath: str) -> dict:
    """读取图片真实分辨率、画幅方向及 PNG 内嵌 AI 生成元数据"""
    if not Image:
        return {}
    try:
        with Image.open(filepath) as im:
            w, h = im.size
            ratio = "竖构图" if h > w * 1.15 else ("横构图" if w > h * 1.15 else "方构图")
            res_tag = "4K超清" if max(w, h) >= 3000 else ("高清大图" if max(w, h) >= 1600 else "")
            ai_meta = ""
            for k in ("parameters", "prompt", "Software", "Comment", "Description"):
                if k in im.info and isinstance(im.info[k], str):
                    ai_meta += " " + im.info[k][:300]
            return {"width": w, "height": h, "orientation": ratio, "res_tag": res_tag, "ai_meta": ai_meta.strip()}
    except Exception:
        return {}


def _render_text_cover(title: str, subtitle: str, badge: str) -> bytes:
    """当 PPTX/DOCX 内无位图时，用真实标题文字渲染一张干净的 16:9 白色文档封面缩略图"""
    img = Image.new("RGB", (480, 300), (248, 248, 250))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 479, 299], outline=(228, 228, 231), width=2)
    draw.rounded_rectangle([28, 26, 92, 52], radius=5, fill=(24, 24, 27))
    f_badge = _load_cn_font(13)
    f_title = _load_cn_font(22)
    f_sub = _load_cn_font(14)
    draw.text((40, 31), badge[:5], fill=(255, 255, 255), font=f_badge)

    clean_t = re.sub(r"\s+", " ", title).strip() or "未命名文档"
    lines = [clean_t[i:i + 16] for i in range(0, min(len(clean_t), 48), 16)]
    y = 78
    for ln in lines:
        draw.text((28, y), ln, fill=(9, 9, 11), font=f_title)
        y += 34

    clean_s = re.sub(r"\s+", " ", subtitle).strip()[:60]
    if clean_s:
        draw.text((28, min(y + 12, 245)), clean_s[:26], fill=(113, 113, 122), font=f_sub)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=86)
    return buf.getvalue()


def _pptx_cover_bytes(filepath: str, fallback_title: str, snippet: str) -> bytes:
    with zipfile.ZipFile(filepath, "r") as z:
        names = set(z.namelist())
        # 1. 优先提取 PowerPoint 原生保存的首页缩略图
        for thumb_name in ("docProps/thumbnail.jpeg", "docProps/thumbnail.jpg", "docProps/thumbnail.png"):
            if thumb_name in names:
                return _resize_image_bytes(z.read(thumb_name))

        # 2. 提取第1页幻灯片引用的首张主视觉图片
        rels_path = "ppt/slides/_rels/slide1.xml.rels"
        if rels_path in names:
            root = ET.fromstring(z.read(rels_path))
            candidates = []
            for rel in root:
                target = rel.attrib.get("Target", "")
                if "media/" in target:
                    media_path = "ppt/" + target.lstrip("./").replace("../", "")
                    if media_path in names and os.path.splitext(media_path)[1].lower() in IMAGE_EXTS:
                        raw = z.read(media_path)
                        candidates.append((len(raw), raw))
            if candidates:
                candidates.sort(key=lambda x: x[0], reverse=True)
                return _resize_image_bytes(candidates[0][1])

        # 3. 提取第1页文字渲染真实标题封面卡
        slide1_text = ""
        if "ppt/slides/slide1.xml" in names:
            sroot = ET.fromstring(z.read("ppt/slides/slide1.xml"))
            slide1_text = " ".join(el.text.strip() for el in sroot.iter() if el.tag.endswith("}t") and el.text)
        return _render_text_cover(slide1_text or fallback_title, snippet, "PPT")


def _docx_cover_bytes(filepath: str, fallback_title: str, snippet: str) -> bytes:
    with zipfile.ZipFile(filepath, "r") as z:
        media = [
            n for n in z.namelist()
            if n.startswith("word/media/") and os.path.splitext(n)[1].lower() in IMAGE_EXTS
        ]
        if media:
            media.sort(key=lambda n: z.getinfo(n).file_size, reverse=True)
            if z.getinfo(media[0]).file_size > 8192:
                return _resize_image_bytes(z.read(media[0]))
    return _render_text_cover(fallback_title, snippet, "DOC")


def _to_jpeg(im, max_side: int) -> bytes:
    im = ImageOps.exif_transpose(im)
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        # 采样不透明像素平均亮度：浅色/白色/黄色透明 PNG 自动衬深空灰底，深色图标衬浅雾底，杜绝白底吞白图
        sample = rgba.resize((32, 32), Image.Resampling.BILINEAR)
        vis = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b, a in sample.getdata() if a > 36]
        avg_luma = (sum(vis) / len(vis)) if vis else 200
        matte = (24, 30, 44) if avg_luma >= 145 else (232, 236, 244)
        bg = Image.new("RGB", rgba.size, matte)
        bg.paste(rgba, mask=rgba.split()[3])
        im = bg
    else:
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=86)
    return buf.getvalue()


def _resize_image_bytes(raw_bytes: bytes, max_side: int = 520) -> bytes:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        return _to_jpeg(im, max_side)


def _resize_image_file(filepath: str, max_side: int = 520) -> bytes:
    """按路径解码缩略图。JPEG 先 draft 降到半幅再转码：
    1 亿像素的扫描图原本要 300~380MB 内存，draft 后只占十几 MB，速度也快一个数量级。"""
    with Image.open(filepath) as im:
        try:
            im.draft(None, (max_side * 2, max_side * 2))
        except (AttributeError, ValueError, OSError, NotImplementedError):
            pass
        return _to_jpeg(im, max_side)


def get_or_create_thumbnail(record: dict):
    """生成并缓存记录对应的 JPEG 缩略图字节，不支持预览的类型返回 None"""
    if not Image:
        return None
    os.makedirs(THUMB_CACHE_DIR, exist_ok=True)
    ext = record["ext"].lower()
    filepath = record["abs_path"]
    if not os.path.isfile(filepath):
        return None

    cache_key = f"{record.get('fingerprint', record['id'])}_{ext.strip('.')}_v2.jpg"
    cache_path = os.path.join(THUMB_CACHE_DIR, cache_key)
    if os.path.isfile(cache_path):
        with open(cache_path, "rb") as f:
            return f.read()

    out_bytes = None
    try:
        if ext in IMAGE_EXTS:
            if os.path.getsize(filepath) > MAX_THUMB_SOURCE_BYTES:
                return None
            with _THUMB_LOCK:
                out_bytes = _resize_image_file(filepath)
        elif ext == ".pdf" and fitz:
            with _THUMB_LOCK:
                doc = fitz.open(filepath)
                try:
                    if len(doc) > 0:
                        pix = doc[0].get_pixmap(matrix=fitz.Matrix(1.2, 1.2), alpha=False)
                        out_bytes = _resize_image_bytes(pix.tobytes("png"))
                finally:
                    doc.close()
        elif ext == ".pptx":
            with _THUMB_LOCK:
                out_bytes = _pptx_cover_bytes(filepath, os.path.splitext(record["filename"])[0], record.get("snippet", ""))
        elif ext == ".docx":
            with _THUMB_LOCK:
                out_bytes = _docx_cover_bytes(filepath, os.path.splitext(record["filename"])[0], record.get("snippet", ""))
        else:
            # CAD/SU/3dsMax 等工程源文件：自动寻找同目录下同名或首个预览图作为封面
            stem = os.path.splitext(filepath)[0]
            for p_ext in (".jpg", ".jpeg", ".png", ".webp"):
                companion = stem + p_ext
                if os.path.isfile(companion):
                    if os.path.getsize(companion) > MAX_THUMB_SOURCE_BYTES:
                        break
                    with _THUMB_LOCK:
                        out_bytes = _resize_image_file(companion)
                    break
    except Exception:
        out_bytes = None

    if out_bytes:
        try:
            with open(cache_path, "wb") as f:
                f.write(out_bytes)
        except OSError:
            pass
    return out_bytes
