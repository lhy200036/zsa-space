# -*- coding: utf-8 -*-
"""高区分度创意/建筑专业八大文件类别引擎 + 真实置信度评分（低置信诚实标注待确认，绝不盲猜）"""
import os
import re

MEDIA_CATEGORY_ORDER = [
    "VI平面", "3D空间", "视频成片", "策划PPT",
    "CAD图纸", "标书造价", "实景图库", "文档合同",
]

_VI_KWS = (
    "vi", "视觉识别", "导视", "校徽", "logo", "画册", "海报", "展板", "文化墙", "品牌手册",
    "平面", "辅助图形", "色板", "马卡龙", "延展", "图标", "icon", "元素", "切图", "展架",
    "易拉宝", "门头", "标牌", "导览", "横幅", "贴纸", "主视觉", "banner", "ui", "字体",
)
_VI_ASSET_RE = re.compile(r"(?:^|[\s_\-/])(?:资源\s*\d+|asset[\s_\-]?\d+|图层\s*\d+|画板\s*\d+)", re.I)
_3D_KWS = ("效果图", "渲染", "鸟瞰", "3d", "透视", "模型", "漫游", "su", "corona", "vray", "lumion", "enscape")
_PPT_KWS = ("方案", "策划", "汇报", "概念", "提报", "设计说明", "deck", "ppt")
_BID_KWS = ("标书", "投标", "招标", "造价", "预算", "结算", "清单", "报价", "控制价", "施工组织")
_CAD_KWS = ("施工图", "平面图", "立面图", "剖面图", "大样图", "强弱电", "暖通", "给排水", "审图", "cad")
_VIDEO_KWS = ("视频", "宣传片", "成片", "航拍", "剪辑", "探校", "vlog", "片头")
_PHOTO_KWS = ("实景", "实拍", "完工", "航拍", "开校", "现场", "活动", "照片", "摄影", "campus", "dsc", "img_")


def classify_media_category_with_confidence(filename: str, rel_path: str, ext: str, security: str = "") -> tuple:
    """返回 (media_category, confidence_0_to_100, reason)"""
    if (security or "").startswith("🔴L4"):
        return "财务红线", 99, "财务敏感红线强规则"
    e = (ext or os.path.splitext(filename or "")[1]).lower()
    low = f"{filename} {rel_path}".lower()

    # 1. 强特征专业工程后缀 -> 96~98% 高置信
    if e in {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".wmv", ".flv", ".webm", ".mts", ".prproj", ".aep"}:
        return "视频成片", 98, f"专业视频/剪辑格式({e})"
    if e in {".max", ".skp", ".c4d", ".fbx", ".obj", ".blend", ".rvt", ".3dm", ".ls8", ".ls10", ".ls11", ".ls12", ".glb"}:
        return "3D空间", 98, f"专业3D/空间模型格式({e})"
    if e in {".ai", ".psd", ".psb", ".cdr", ".eps", ".svg", ".indd", ".sketch", ".fig"}:
        return "VI平面", 98, f"专业平面/VI源文件({e})"
    if e in {".dwg", ".dxf", ".dwf"}:
        return "CAD图纸", 98, f"专业CAD工程图格式({e})"
    if e in {".ppt", ".pptx", ".key", ".dps"}:
        return "策划PPT", 96, f"演示汇报格式({e})"
    if e in {".gbq", ".gbq5", ".gbq6", ".gccp"}:
        return "标书造价", 98, f"专业造价软件格式({e})"

    # 2. 图片：精准区分 VI切图 / 3D效果图 / 实景照片，透明切图如 资源1.png 自动归 VI平面
    if e in {".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff", ".bmp", ".raw", ".cr2", ".arw"}:
        if any(k in low for k in _3D_KWS):
            return "3D空间", 91, "图片命中3D/渲染语义"
        if _VI_ASSET_RE.search(low) or any(k in low for k in _VI_KWS):
            return "VI平面", 90, "图片命中VI/平面切图特征"
        if any(k in low for k in _PHOTO_KWS):
            return "实景图库", 90, "图片命中实景/拍摄特征"
        if e == ".png":
            return "VI平面", 68, "PNG无明确业务词(倾向VI切图，建议确认或AI看图)"
        return "实景图库", 66, "无业务词常规图像(建议确认或AI看图)"

    # 3. PDF / Word / Excel
    if e == ".pdf":
        if any(k in low for k in _CAD_KWS): return "CAD图纸", 90, "PDF命中施工图语义"
        if any(k in low for k in _VI_KWS): return "VI平面", 90, "PDF命中VI/画册语义"
        if any(k in low for k in _BID_KWS): return "标书造价", 90, "PDF命中招投标/造价语义"
        if any(k in low for k in _PPT_KWS): return "策划PPT", 88, "PDF命中方案/汇报语义"
        return "文档合同", 74, "常规PDF文档"
    if e in {".xls", ".xlsx", ".csv", ".et"}:
        return "标书造价", 88 if any(k in low for k in _BID_KWS) else 72, "电子表格"
    if e in {".doc", ".docx", ".wps"}:
        if any(k in low for k in _BID_KWS): return "标书造价", 90, "Word命中标书/施组语义"
        if any(k in low for k in _PPT_KWS): return "策划PPT", 86, "Word命中方案策划语义"
        return "文档合同", 82, "通用Word文档"

    if any(k in low for k in _VIDEO_KWS):
        return "视频成片", 85, "命中视频语义"
    return "文档合同", 60, "未知后缀默认归入文档(建议复核)"


def classify_media_category(filename: str, rel_path: str, ext: str, security: str = "") -> str:
    return classify_media_category_with_confidence(filename, rel_path, ext, security)[0]
