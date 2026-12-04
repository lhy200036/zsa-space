# -*- coding: utf-8 -*-
"""生成贴合『国际学校与教育空间』的十年模拟资料集（含真实 PPTX 封面图、高清渲染图、Word、Excel 与财务红线样本）"""

import io
import os
import zipfile
import openpyxl
from PIL import Image, ImageDraw, ImageFont


def _cn_font(size: int):
    for fp in (
        r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ):
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _make_cover_image(title: str, sub: str, bg_top: tuple, bg_bot: tuple) -> bytes:
    w, h = 800, 500
    img = Image.new("RGB", (w, h), bg_top)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        c = tuple(int(bg_top[i] * (1 - t) + bg_bot[i] * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)
    draw.rounded_rectangle([48, 44, 210, 80], radius=18, fill=(255, 255, 255))
    draw.text((66, 51), "ZSA · CAMPUS", fill=bg_top, font=_cn_font(16))
    draw.text((48, 155), title, fill=(255, 255, 255), font=_cn_font(36))
    draw.text((48, 220), sub, fill=(235, 242, 255), font=_cn_font(20))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _make_pptx_with_cover(path: str, slide_title: str, body_text: str, cover_bytes: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{slide_title} {body_text}</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("docProps/thumbnail.jpeg", cover_bytes)
        z.writestr("ppt/slides/slide1.xml", slide_xml)


def _make_docx(path: str, text: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", doc_xml)


def _make_xlsx(path: str, sheet_title: str, rows: list):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title
    for r in rows:
        ws.append(r)
    wb.save(path)


def _make_raw(path: str, data: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def generate_zsa_10yr_demo(base_dir: str) -> str:
    os.makedirs(base_dir, exist_ok=True)

    # 1. 国际学校汇报 PPTX（自带真实视觉封面！）
    c1 = _make_cover_image("上海双语国际学校 · 未来学习中心", "STEAM 创客实验室与阶梯图书馆室内设计汇报", (55, 48, 163), (37, 99, 235))
    _make_pptx_with_cover(
        os.path.join(base_dir, "2025_上海双语国际学校(中标完工)", "2025_中盛_上海双语国际学校STEAM创客与图书馆汇报PPT_中标定稿.pptx"),
        "上海双语国际学校未来学习中心",
        "中盛建筑装饰设计：涵盖IB国际学校阶梯图书馆、STEAM创客教室、北欧原木亲生物设计，已中标完工。",
        c1,
    )

    # 2. 维创文化 - 国际学校校园导视 VI 与校史馆 PPTX + 导视效果图
    c2 = _make_cover_image("深圳湾区国际书院 · 校园导视 VI", "维创文化品牌梳理 · 校徽吉祥物与校史文化馆", (217, 119, 6), (234, 88, 12))
    _make_pptx_with_cover(
        os.path.join(base_dir, "2025_深圳湾区国际学校文化VI", "2025_维创_湾区国际学校文化梳理与校园导视VI手册_定稿精品.pptx"),
        "湾区国际学校品牌视觉识别系统",
        "维创文化：国际学校文化理念梳理、校园导视标牌系统、校史馆策划方案。",
        c2,
    )
    c3 = _make_cover_image("国际学校阶梯阅读馆 · 3D渲染定稿", "3dsMax + Corona 室内效果图 · 自然采光原木风", (13, 148, 136), (5, 150, 105))
    d_3d = os.path.join(base_dir, "2025_国际学校图书馆3D模型包")
    _make_raw(os.path.join(d_3d, "2025_国际学校阶梯图书馆室内效果图_最终渲染.jpg"), c3)
    _make_raw(os.path.join(d_3d, "2025_国际学校阶梯图书馆室内3D模型_定稿.max"), b"3DSMAX_CAMPUS_LIBRARY_2025")
    for i in range(6):
        _make_raw(os.path.join(d_3d, "maps", f"oak_wood_tex_{i}.jpg"), f"TEX_{i}".encode())

    # 3. 户外探索景观 SU（故意缺伴生预览图，演示体检预警）
    _make_raw(os.path.join(base_dir, "2024_双语幼儿园户外探索景观SU", "2024_蒙台梭利幼儿园户外自然教育景观SU模型.skp"), b"SKETCHUP_K12_PARK")

    # 4. 海芯科技 - 智慧校园互动橱窗与班牌
    _make_xlsx(os.path.join(base_dir, "海芯智慧校园设备库", "2026_海芯橱窗_国际学校透明互动屏与智慧班牌选型表_定稿.xlsx"), "海芯校园产品", [
        ["设备型号", "业务板块", "校园应用场景", "公开报价"],
        ["HX-EDU-55T", "海芯橱窗", "国际学校校史馆透明全息展柜、班级门口互动橱窗", "¥26,800"],
    ])

    # 5. 工程部 - 暑期改造施工组织 + 内部成本底表(L2) + CAD备份废稿(.bak)
    _make_docx(os.path.join(base_dir, "2024_国际高中暑期改造工程", "2024_国际部黑匣子剧场声学装修与强弱电施工组织设计_定稿.docx"),
               "中盛建筑工程部：暑期工期表、礼堂剧场声学木饰面、护眼照明强弱电综合布线及甲醛检测达标工艺。")
    _make_xlsx(os.path.join(base_dir, "2024_投标造价底稿", "2024_实验学校报告厅工程量清单与供应商底价毛利率测算.xlsx"), "成本底表", [
        ["分项", "供应商底价", "对外报价", "内部让利毛利率测算"],
        ["环保E0级声学吸音板", "190元/平", "275元/平", "30.9%"],
    ])
    _make_raw(os.path.join(base_dir, "2019_早期老图纸", "2019_某小学教学楼改造平面施工图.bak"), b"AUTOCAD_BACKUP_JUNK")

    # 6. 自媒体完工实景海报 + 重复副本 + 财务红线账目(L4)
    c4 = _make_cover_image("秋季开学实拍 · 国际校区航拍成片", "自媒体探校实景大片 · 礼堂与风雨操场", (124, 58, 237), (219, 39, 119))
    _make_raw(os.path.join(base_dir, "2025_自媒体探校实拍", "2025_双语国际学校开学实景航拍封面_精品.jpg"), c4)
    _make_docx(os.path.join(base_dir, "旧盘待清理杂项", "暑期改造方案_备份_副本.docx"),
               "中盛建筑工程部：暑期工期表、礼堂剧场声学木饰面、护眼照明强弱电综合布线及甲醛检测达标工艺。")
    _make_xlsx(os.path.join(base_dir, "旧盘待清理杂项", "2025年11月_中盛建筑资产负债表与出纳银行流水日记账.xlsx"), "财务流水", [
        ["日期", "摘要", "记账凭证", "银行对账单金额"],
        ["2025-11-30", "基本户出纳日记账与增值税纳税申报表", "记-092", "¥1,580,000"],
    ])
    return os.path.abspath(base_dir)
