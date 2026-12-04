# -*- coding: utf-8 -*-
"""超精细项目名称归一化、年月时间、阶段版本与全自动服务器目录树生成器"""
import os
import re
from media_taxonomy import classify_media_category_with_confidence
from date_audit import compute_audit_verdict

NOISE_DIRS = {
    "桌面", "desktop", "downloads", "下载", "新建文件夹", "资料", "文档", "项目",
    "old", "backup", "temp", "tmp", "归档", "旧盘待清理杂项", "早期老图纸",
    "投标造价底稿", "自媒体探校实拍", "海芯智慧校园设备库",
    "pic", "pics", "jpg", "jpeg", "png", "raw", "cr2", "cr3", "mov", "mp4",
    "其他", "照片", "照片成品", "手机", "全部素材", "改造前", "改造后",
    "合照", "原图", "成片", "素材", "视频", "图片", "导出", "精选", "未分类",
}
PROJECT_ENTITY_RE = re.compile(
    r"([\u4e00-\u9fa5A-Za-z0-9]{2,18}?(?:国际学校|双语学校|实验学校|幼儿园|国际书院|书院|中学|小学|高中|校区|校园|图书馆|剧场|博物馆|文化中心|展示馆|产业园|科技园|体育馆|医院|酒店|广场|大厦|工程))"
)
STAGE_RULES = [
    ("过程草稿", ["废稿", "草稿", "测试", "备份", "临时", "bak", "old", "copy", "副本"]),
    ("中标与投标", ["中标", "投标", "招标", "标书", "商务标", "技术标", "施工组织"]),
    ("造价与清单", ["造价", "预算", "结算", "工程量清单", "报价", "控制价"]),
    ("竣工实景", ["实景", "实拍", "航拍", "探校", "完工", "成片", "宣传片", "开校"]),
    ("品牌VI", ["vi", "视觉识别", "导视", "校徽", "logo", "文化梳理", "画册", "展板"]),
    ("3D与渲染", ["渲染", "效果图", "3d", "模型", "鸟瞰", "max", "skp", "lumion", "corona"]),
    ("施工图深化", ["施工图", "平面图", "立面图", "大样", "强弱电", "审图", "cad", "dwg"]),
    ("制度与资质", ["制度", "合同", "协议", "营业执照", "资质", "证书", "台账"]),
    ("前期方案", ["方案", "概念", "策划", "汇报", "ppt", "学习中心", "设计说明"]),
]
BAD_FS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def _safe_seg(name: str, fallback: str = "未分类") -> str:
    s = BAD_FS_CHARS.sub("_", (name or "").strip()).strip(". _")
    return s[:42] or fallback


def extract_month(filename: str, rel_path: str, mtime_str: str, year_str: str) -> str:
    text = f"{filename} {rel_path}"
    m = re.search(r"(20[12]\d)[\-_年\.](0?[1-9]|1[0-2])(?:\D|$)", text)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    m2 = re.search(r"(?<!\d)(20[12]\d)(0[1-9]|1[0-2])(?!\d)", text)
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}"
    if mtime_str and len(mtime_str) >= 7 and mtime_str[:4] == str(year_str):
        return mtime_str[:7]
    return f"{year_str}-01"


def extract_project_name(filename: str, rel_path: str, entity: str, doctype: str) -> str:
    if doctype in {"09-合同范本与公司制度", "10-公司资质与荣誉证书"}:
        return "公司通用制度与资质"

    stem = os.path.splitext(filename or "")[0]
    parts = [p for p in (rel_path or "").replace("\\", "/").split("/")[:-1] if p]

    # 1. 优先从目录名与文件名里提取规范的项目实体名（保证散落多处的同项目文件归一）
    for src in (stem, " ".join(reversed(parts))):
        clean = re.sub(r"^(20\d{2}[\-_年]?|\d{6,8}[\-_]?|demo_|中盛_|维创_|海芯_)+", "", src).strip("_- ")
        m = PROJECT_ENTITY_RE.search(clean)
        if m:
            cand = re.sub(r"^(20\d{2}[\-_]?|中盛|维创|海芯|demo)[_\-\s]*", "", m.group(1)).strip("_- ")
            if len(cand) >= 3:
                return _safe_seg(cand)

    # 2. 回退到非噪声业务子目录名
    for p in reversed(parts):
        cleaned = re.sub(r"^(20\d{2}[\-_]?|demo_)", "", p)
        cleaned = re.sub(r"(\(.*?\)|（.*?）|3D模型包|源文件|最终版|定稿)$", "", cleaned).strip("_- ")
        if cleaned and cleaned.lower() not in NOISE_DIRS and len(cleaned) >= 2:
            return _safe_seg(cleaned)

    # 3. 回退到文件名主体前段（剥离日期与年月前缀）
    stem_clean = re.sub(r"^(20\d{2}(?:年\d{1,2}月)?[\-_]?|\d{6,8}[\-_]?|中盛_|维创_|海芯_)+", "", stem).strip("_- ")
    tok = re.split(r"[_\-\s]+", stem_clean)[0]
    if len(tok) >= 3 and not tok.isdigit() and not re.match(r"^年?\d{1,2}月?$", tok):
        return _safe_seg(tok)
    return "待归属项目"


def detect_stage_and_version(filename: str, rel_path: str, doctype: str, quality: str):
    low = f"{filename} {rel_path} {doctype}".lower()
    stage = "常规资料"
    for label, kws in STAGE_RULES:
        if any(k in low for k in kws):
            stage = label
            break

    vm = re.search(r"\b(v\d+(?:\.\d+)?)\b", low)
    if "中标" in low:
        ver = "中标定稿"
    elif any(k in low for k in ("定稿", "终版", "最终")):
        ver = "定稿"
    elif vm:
        ver = vm.group(1).upper()
    elif "建议清理" in (quality or ""):
        ver = "过程废稿"
    else:
        ver = "标准版"
    return stage, ver


def build_auto_server_rel_dir(item: dict) -> str:
    sec = item.get("dim8_security", "")
    if sec.startswith("🔴L4"):
        return "🔴L4_财务红线拦截(严禁入库)"
    bucket = _safe_seg(item.get("target_dir", "02_设计部_模型与视觉资产库"))
    year = _safe_seg(str(item.get("dim5_year", "2026")))
    proj = _safe_seg(item.get("project_name", "待归属项目"))
    cat_seg = _safe_seg(item.get("media_category") or item.get("dim4_doctype", "通用资料"))
    return f"{bucket}/{year}/{proj}/{cat_seg}"


def enrich_record_fine_tags(item: dict) -> dict:
    if not item.get("dim5_month"):
        item["dim5_month"] = extract_month(
            item.get("filename", ""), item.get("rel_path", ""),
            item.get("mtime_str", ""), item.get("dim5_year", "待核实"),
        )
    if item.get("dim8_security", "").startswith("🔴L4"):
        item["project_name"] = "财务红线隔离"
    else:
        item["project_name"] = extract_project_name(
            item.get("filename", ""), item.get("rel_path", ""),
            item.get("dim1_entity", ""), item.get("dim4_doctype", ""),
        )
    stage, ver = detect_stage_and_version(
        item.get("filename", ""), item.get("rel_path", ""),
        item.get("dim4_doctype", ""), item.get("dim7_quality", ""),
    )
    item["stage"] = stage
    item["version_tag"] = ver
    mc, mc_conf, mc_reason = classify_media_category_with_confidence(
        item.get("filename", ""), item.get("rel_path", ""),
        item.get("ext", ""), item.get("dim8_security", ""),
    )
    item["media_category"] = mc
    item["category_confidence"] = mc_conf
    item["category_reason"] = mc_reason
    status, reasons = compute_audit_verdict(item)
    item["audit_status"] = status
    item["audit_reasons"] = reasons
    item["needs_confirm"] = (status == "review")
    item["auto_server_rel_dir"] = build_auto_server_rel_dir(item)

    tags = list(item.get("dim6_tags") or [])
    for extra in (f"类别:{item['media_category']}", f"项目:{item['project_name']}", f"阶段:{stage}", f"年月:{item['dim5_month']}"):
        if extra not in tags:
            tags.append(extra)
    item["dim6_tags"] = tags
    return item
