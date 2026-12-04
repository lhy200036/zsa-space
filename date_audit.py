# -*- coding: utf-8 -*-
"""防误判时间解析器 + Windows系统垃圾过滤 + 资料标签零误标审查判定引擎"""
import re
from datetime import datetime

SYSTEM_JUNK_DIRS = {
    "$recycle.bin", "system volume information", "config.msi", "recovery",
    "msocache", "perflogs", "$windows.~bt", "$windows.~ws", "found.000",
    "appdata", "programdata", "windows", "program files", "program files (x86)",
}
SYSTEM_JUNK_FILES = {
    "pagefile.sys", "hiberfil.sys", "swapfile.sys", "dumpstack.log.tmp",
    "dumpstack.log", "thumbs.db", "desktop.ini", ".ds_store", "bootmgr",
    "bootnxt", "ntuser.dat", "usrclass.dat",
}

# 剔除相机快门号（IMG_2026、A96A2026、DSC_2019、P1012022 等 4 位序号）与像素尺寸，保留 8 位真日期如 DJI_20220126
_CAM_SERIAL_RE = re.compile(
    r"(?i)(?:^|(?<=[^a-z0-9]))"
    r"(?:img|dscf?|dscn|dji|gopr|gx|gh|mvi|mov|vid|pano|raw|sam|_?mg|pic|photo|sn|no|fig|clip|cam|[a-z]\d{2}[a-z])"
    r"[_\-\s]?\d{4}(?!\d)"
)
_DIM_NUM_RE = re.compile(r"(?i)\b\d{3,5}\s*[x×\*]\s*\d{3,5}\b|\b\d{4}(?:px|mm|cm|dpi|kb|mb|gb)\b")
_CN_SERIAL_RE = re.compile(r"(?:资源|图层|编号|序号|帧|第|副本|照片|图)\s*[_\-]?\s*\d{4}(?!\d)")

_FULL_DATE_RE = re.compile(r"(?<!\d)(20[12]\d)[\-_\.\/年\s]+(0?[1-9]|1[0-2])(?:[\-_\.\/月\s]+(0?[1-9]|[12]\d|3[01])日?|月)?(?!\d)")
_COMPACT_8_RE = re.compile(r"(?<!\d)(20[12]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")
_COMPACT_6_RE = re.compile(r"(?<!\d)(20[12]\d)(0[1-9]|1[0-2])(?=\D|$)")
_SHORT_CN_YM_RE = re.compile(r"(?<!\d)(1[5-9]|2[0-9])\s*年[\s/\\_\-\.]*(1[0-2]|0?[1-9])\s*月")
_SHORT_CN_Y_RE = re.compile(r"(?<!\d)(1[5-9]|2[0-9])\s*年")
_BARE_YEAR_RE = re.compile(r"(?<!\d)(201\d|202\d)(?=年|[\-_\.\s/\\]|[\u4e00-\u9fa5]|$)")


def is_system_junk(name: str, is_dir: bool = False) -> bool:
    low = (name or "").strip().lower()
    if not low or low.startswith("~$") or low.startswith("._"):
        return True
    if is_dir:
        return low in SYSTEM_JUNK_DIRS or low.startswith("$")
    return low in SYSTEM_JUNK_FILES or low.endswith(".sys") or low.startswith("dumpstack.log")


def strip_non_date_numbers(text: str) -> str:
    s = _CAM_SERIAL_RE.sub(" ", text or "")
    s = _DIM_NUM_RE.sub(" ", s)
    return _CN_SERIAL_RE.sub(" ", s)


def _valid_year(y: int, max_year: int) -> bool:
    return 2010 <= y <= max_year


def _extract_strong_date(text: str, max_year: int):
    clean = strip_non_date_numbers(text)
    for rx in (_FULL_DATE_RE, _COMPACT_8_RE, _COMPACT_6_RE):
        for m in rx.finditer(clean):
            y, mo = int(m.group(1)), int(m.group(2))
            if _valid_year(y, max_year):
                return y, f"{y}-{mo:02d}"
    for m in _SHORT_CN_YM_RE.finditer(clean):
        y, mo = 2000 + int(m.group(1)), int(m.group(2))
        if _valid_year(y, max_year):
            return y, f"{y}-{mo:02d}"
    return None, None


def _extract_bare_year(text: str, max_year: int):
    clean = strip_non_date_numbers(text)
    for m in _BARE_YEAR_RE.finditer(clean):
        y = int(m.group(1))
        if _valid_year(y, max_year):
            return y
    for m in _SHORT_CN_Y_RE.finditer(clean):
        y = 2000 + int(m.group(1))
        if _valid_year(y, max_year):
            return y
    return None


def resolve_authentic_date(filename: str, rel_path: str, mtime_year: int, mtime_str: str, doc_type: str = "") -> dict:
    """严格基于可溯源证据提取年份与月份，严禁将相机编号/异常时间戳瞎编为年份。"""
    max_year = datetime.now().year
    parent = "/".join((rel_path or "").replace("\\", "/").split("/")[:-1])

    p_y, p_ym = _extract_strong_date(parent, max_year)
    f_y, f_ym = _extract_strong_date(filename or "", max_year)
    p_by = p_y or _extract_bare_year(parent, max_year)
    f_by = f_y or _extract_bare_year(filename or "", max_year)

    conflict = bool(p_by and f_by and p_by != f_by)
    mt_ok = _valid_year(int(mtime_year or 0), max_year)
    mt_ym = mtime_str[:7] if (mtime_str and len(mtime_str) >= 7) else ""

    if p_y:
        year, ym, src, conf = str(p_y), p_ym, "路径明确日期", 98
    elif f_y:
        year, ym, src, conf = str(f_y), f_ym, "文件名明确日期", 96
    elif p_by:
        ym = mt_ym if (mt_ok and mt_ym.startswith(f"{p_by}-")) else f"{p_by}-01"
        year, src, conf = str(p_by), "目录年份", 92
    elif f_by:
        ym = mt_ym if (mt_ok and mt_ym.startswith(f"{f_by}-")) else f"{f_by}-01"
        year, src, conf = str(f_by), "文件名年份", 88
    elif mt_ok:
        year, ym, src, conf = str(int(mtime_year)), (mt_ym or f"{int(mtime_year)}-01"), "文件修改时间", 76
    else:
        year, ym, src, conf = "待核实", "待核实", "时间戳异常(待核实)", 20

    if doc_type in {"09-合同范本与公司制度", "10-公司资质与荣誉证书"}:
        era = "长期有效(制度/资质)"
    elif year == "待核实":
        era = "年份待核实"
    elif int(year) >= 2024:
        era = "近3年精品期(2024-2026)"
    elif int(year) >= 2021:
        era = "中期沉淀(2021-2023)"
    else:
        era = "早期历史档(2016-2020)"

    return {
        "dim5_year": year, "dim5_month": ym, "dim5_era": era,
        "year_source": src, "year_confidence": conf, "year_conflict": conflict,
    }


def compute_audit_verdict(rec: dict) -> tuple:
    """输出 (audit_status, audit_reasons)：verified=已人工审定锁定，review=待审查，auto=高置信通过。"""
    if rec.get("audit_status") == "verified":
        return "verified", []
    reasons = []
    sec = rec.get("dim8_security", "")
    qual = rec.get("dim7_quality", "")
    if sec.startswith("🔴L4") or qual.startswith("🗑️"):
        return "auto", []

    if rec.get("dim5_year") in ("", "未知", "待核实") or int(rec.get("year_confidence", 80)) < 60:
        reasons.append("时间异常待核实")
    elif rec.get("year_conflict"):
        reasons.append("路径与文件名年份冲突")

    if int(rec.get("category_confidence", 90)) < 85:
        reasons.append("文件类别置信度偏低")
    if (rec.get("project_name") or "") in ("", "待归属项目"):
        reasons.append("项目归属待确认")
    if (rec.get("dim1_entity") or "").startswith("未定主体"):
        reasons.append("公司主体待确认")

    return ("review" if reasons else "auto"), reasons
