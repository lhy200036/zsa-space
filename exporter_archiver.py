# -*- coding: utf-8 -*-
"""中盛建筑（ZSA）总目录索引表导出（Excel + AI Markdown）与非破坏性安全复制归档器"""

import os
import shutil
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

HEADERS = [
    "序号", "原文件名", "推荐标准归档名", "维度1:归属主体", "维度2:业务板块",
    "维度3:责任部门", "维度4:资料形态", "维度5:年份", "维度5:时效分期",
    "维度6:详细业态与风格标签", "维度7:质量与清理等级", "维度8:保密与AI路由权限",
    "推荐归档目录", "体检预警提示", "文件大小(KB)", "原相对路径", "内容摘要"
]


def _row_values(r: dict) -> list:
    return [
        r["id"], r["filename"], r["suggested_name"], r["dim1_entity"], r["dim2_business"],
        r["dim3_dept"], r["dim4_doctype"], r["dim5_year"], r["dim5_era"],
        " | ".join(r["dim6_tags"]), r["dim7_quality"], r["dim8_security"],
        r["target_dir"], "；".join(r["warnings"]) or "正常", r["size_kb"], r["rel_path"], r["snippet"]
    ]


def _style_sheet(ws, rows_data: list):
    header_fill = PatternFill("solid", fgColor="162B4D")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    red_fill = PatternFill("solid", fgColor="FDE8E8")
    gold_fill = PatternFill("solid", fgColor="FFFBEB")
    junk_fill = PatternFill("solid", fgColor="F3F4F6")

    ws.append(HEADERS)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"

    for r in rows_data:
        ws.append(_row_values(r))
        row_idx = ws.max_row
        sec = r["dim8_security"]
        qual = r["dim7_quality"]
        fill = red_fill if sec.startswith("🔴L4") else (gold_fill if qual.startswith("⭐S级") else (junk_fill if qual.startswith("🗑️") else None))
        if fill:
            for c in ws[row_idx]:
                c.fill = fill

    widths = [6, 28, 36, 14, 22, 24, 22, 8, 20, 36, 26, 30, 28, 34, 12, 34, 45]
    for idx, w in enumerate(widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = w


def export_excel_index(records: list, out_xlsx_path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(out_xlsx_path)), exist_ok=True)
    wb = openpyxl.Workbook()
    ws_all = wb.active
    ws_all.title = "01_全量八维打标总表"
    _style_sheet(ws_all, records)

    ws_elite = wb.create_sheet("02_近3年精品首批入库清单")
    elite_rows = [r for r in records if r["dim7_quality"].startswith("⭐S级") and not r["dim8_security"].startswith("🔴L4")]
    _style_sheet(ws_elite, elite_rows)

    ws_warn = wb.create_sheet("03_财务红线拦截与体检预警")
    warn_rows = [r for r in records if r["warnings"] or r["dim7_quality"].startswith("🗑️")]
    _style_sheet(ws_warn, warn_rows)

    wb.save(out_xlsx_path)
    return os.path.abspath(out_xlsx_path)


def export_ai_markdown_index(records: list, out_md_path: str) -> str:
    """生成给 WorkBuddy / 飞书知识库 / 反重力 Skill 直接挂载的轻量路由索引（自动剔除财务红线与废稿）"""
    os.makedirs(os.path.dirname(os.path.abspath(out_md_path)), exist_ok=True)
    safe_rows = [
        r for r in records
        if not r["dim8_security"].startswith(("🔴L4", "🟠L3")) and not r["dim7_quality"].startswith("🗑️")
    ]
    lines = [
        "# 中盛建筑（ZSA）AI 共享知识库总目录路由表",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')} | 可调用安全档案数：{len(safe_rows)} 份（已自动过滤财务账目与过程废稿）",
        "",
        "| 归档目录 | 标准归档文件名 | 主体 | 业务板块 | 责任部门 | 年份 | 详细标签 | AI路由权限 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in safe_rows:
        tags_str = "、".join(r["dim6_tags"][:6])
        lines.append(
            f"| `{r['target_dir']}` | `{r['suggested_name']}` | {r['dim1_entity']} | "
            f"{r['dim2_business']} | {r['dim3_dept']} | {r['dim5_year']} | {tags_str} | {r['dim8_security']} |"
        )
    with open(out_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return os.path.abspath(out_md_path)


def safe_copy_archive(records: list, archive_root: str, skip_junk: bool = True) -> dict:
    """按统一标准目录安全复制归档（原文件夹零改动，L4财务账目强制拦截不入共享盘）"""
    os.makedirs(archive_root, exist_ok=True)
    index_dir = os.path.join(archive_root, "00_总目录索引与AI路由表")
    os.makedirs(index_dir, exist_ok=True)

    copied, blocked_l4, skipped_junk = 0, 0, 0
    for r in records:
        if r["dim8_security"].startswith("🔴L4"):
            blocked_l4 += 1
            continue
        if skip_junk and r["dim7_quality"].startswith("🗑️"):
            skipped_junk += 1
            continue
        src = r["abs_path"]
        if not os.path.isfile(src):
            continue
        dest_folder = os.path.join(archive_root, r["target_dir"])
        os.makedirs(dest_folder, exist_ok=True)
        dest_path = os.path.join(dest_folder, r["suggested_name"])
        if os.path.exists(dest_path):
            stem, ext = os.path.splitext(r["suggested_name"])
            dest_path = os.path.join(dest_folder, f"{stem}_{r['id']}{ext}")
        shutil.copy2(src, dest_path)
        copied += 1

    xlsx_path = export_excel_index(records, os.path.join(index_dir, "中盛建筑_十年资料八维总目录索引表.xlsx"))
    md_path = export_ai_markdown_index(records, os.path.join(index_dir, "00_AI可读知识库总目录索引.md"))
    return {
        "archive_root": os.path.abspath(archive_root),
        "copied_count": copied,
        "blocked_l4_count": blocked_l4,
        "skipped_junk_count": skipped_junk,
        "excel_index": xlsx_path,
        "markdown_index": md_path,
    }
