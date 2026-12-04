# -*- coding: utf-8 -*-
"""中盛建筑（ZSA）精准八维分类器（英文词边界防误伤 + 真实识别依据 + 多模态大模型看图识标签）"""

import base64
import json
import os
import re
import urllib.request
from thumbnail_service import get_or_create_thumbnail
from project_tagger import enrich_record_fine_tags
from date_audit import resolve_authentic_date
from taxonomy_rules import (
    ENTITY_RULES, BUSINESS_RULES, DEPT_RULES, DOC_TYPE_BY_EXT,
    SPACE_STYLE_TAGS, GENERAL_ASSET_TAGS, REDLINE_FINANCE_KEYWORDS,
    HIGH_SENSITIVE_HR_KEYWORDS, INTERNAL_COST_KEYWORDS, JUNK_EXTENSIONS,
    JUNK_NAME_PATTERNS, ELITE_KEYWORDS, ARCHIVE_FOLDER_MAP,
)

UUID_HEX_RE = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}|[0-9a-fA-F]{20,}")


def _strip_hashes(text: str) -> str:
    """剔除 UUID 与长哈希串，杜绝 9f83d6b0 误匹配 '3D' 等低级错误"""
    return UUID_HEX_RE.sub(" ", text or "")


def _has_keyword(kw: str, text_low: str) -> bool:
    kw_low = kw.lower()
    if re.search(r"[a-z0-9]", kw_low):
        pattern = r"(?<![a-z0-9])" + re.escape(kw_low) + r"(?![a-z0-9])"
        return bool(re.search(pattern, text_low))
    return kw_low in text_low


def _score_dict(rules: dict, name_text: str, path_text: str, body_text: str):
    scores = {}
    matched_words = []
    sources = set()
    for label, keywords in rules.items():
        s = 0
        for kw in keywords:
            if _has_keyword(kw, name_text):
                s += 4
                matched_words.append(kw)
                sources.add("文件名")
            elif _has_keyword(kw, path_text):
                s += 2
                matched_words.append(kw)
                sources.add("目录名")
            elif _has_keyword(kw, body_text):
                s += 1
                matched_words.append(kw)
                sources.add("文档正文")
        if s > 0:
            scores[label] = s
    if not scores:
        return None, 0, [], []
    best = max(scores.items(), key=lambda x: x[1])
    return best[0], best[1], list(dict.fromkeys(matched_words))[:8], sorted(sources)


def _detect_doc_type(ext: str, combined: str, has_arch_match: bool) -> str:
    if ext in DOC_TYPE_BY_EXT:
        return DOC_TYPE_BY_EXT[ext]
    mapping = [
        ("10-公司资质与荣誉证书", ["营业执照", "资质证书", "安全生产许可证", "荣誉证书", "等级证书", "ISO"]),
        ("09-合同范本与公司制度", ["合同", "协议", "制度", "考勤", "员工手册", "管理办法", "台账"]),
        ("06-造价预算清单", ["造价", "预算", "结算", "工程量清单", "控制价", "报价表", "广联达", "单价"]),
        ("05-商务标书与技术标", ["投标", "招标", "标书", "商务标", "技术标", "中标通知书", "施工组织"]),
        ("07-供应商与材料样板", ["供应商", "材料样板", "代理产品", "橱窗参数", "设备清单", "集采"]),
        ("02-品牌VI与平面源文件", ["VI手册", "视觉识别", "校徽", "LOGO", "导视", "海报", "画册", "展板"]),
        ("08-实景照片与宣传成片", ["实景", "实拍", "完工照", "航拍", "宣传片", "短视频", "脚本", "推文"]),
        ("04-CAD施工图纸", ["施工图", "平面图", "立面图", "剖面图", "大样图", "审图", "强弱电图"]),
        ("03-3D与SU空间模型", ["效果图", "渲染", "鸟瞰", "3dsMax", "SU模型", "空间模型"]),
        ("01-前期策划方案", ["方案", "策划", "汇报", "概念", "文化梳理", "设计说明"]),
    ]
    for label, kws in mapping:
        if any(_has_keyword(k, combined) for k in kws):
            return label
    if ext in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}:
        return "08-实景照片与宣传成片" if has_arch_match else "视觉图像/参考素材"
    if ext in {".ppt", ".pptx"}:
        return "01-前期策划方案"
    if ext in {".xls", ".xlsx"}:
        return "06-造价预算清单"
    return "01-前期策划方案" if has_arch_match else "通用电子文档"


def _extract_year_and_era(name_path: str, mtime_year: int, doc_type: str):
    clean = _strip_hashes(name_path)
    m = re.search(r"(?<!\d)(201[5-9]|202[0-7])(?!\d)", clean)
    year = int(m.group(1)) if m else mtime_year
    if doc_type in {"09-合同范本与公司制度", "10-公司资质与荣誉证书"}:
        era = "长期有效(制度/资质)"
    elif year >= 2024:
        era = "近3年精品期(2024-2026)"
    elif year >= 2021:
        era = "中期沉淀(2021-2023)"
    else:
        era = "早期历史档(2016-2020)"
    return str(year), era


def classify_all_files(file_records: list) -> list:
    seen_fp = {}
    results = []

    for idx, rec in enumerate(file_records, start=1):
        fn_low = _strip_hashes(rec["filename"]).lower()
        path_low = _strip_hashes(f"{rec.get('root_folder_name', '')} {rec['rel_path']}").lower()
        body_low = _strip_hashes(rec.get("raw_text") or "").lower()
        combined = f"{fn_low} {path_low} {body_low}"

        fp = rec["fingerprint"]
        is_duplicate = fp in seen_fp and rec["size_bytes"] > 0
        dup_of = seen_fp.get(fp, "")
        if not is_duplicate:
            seen_fp[fp] = rec["rel_path"]

        entity, s1, kw1, src1 = _score_dict(ENTITY_RULES, fn_low, path_low, body_low)
        business, s2, kw2, src2 = _score_dict(BUSINESS_RULES, fn_low, path_low, body_low)
        dept, s3, kw3, src3 = _score_dict(DEPT_RULES, fn_low, path_low, body_low)

        has_arch_match = (s1 + s2 + s3) > 0
        all_kws = list(dict.fromkeys(kw1 + kw2 + kw3))
        all_srcs = sorted(set(src1 + src2 + src3))

        # 收集业态、风格及通用视觉/分辨率标签
        detail_tags = []
        for tag_name, kws in SPACE_STYLE_TAGS.items():
            if any(_has_keyword(k, combined) for k in kws):
                detail_tags.append(tag_name)
                has_arch_match = True

        general_hits = []
        for gtag, gkws in GENERAL_ASSET_TAGS.items():
            if any(_has_keyword(k, combined) for k in gkws):
                general_hits.append(gtag)
                detail_tags.append(gtag)

        img_meta = rec.get("img_meta") or {}
        if img_meta.get("res_tag"):
            detail_tags.append(img_meta["res_tag"])
        if img_meta.get("orientation"):
            detail_tags.append(img_meta["orientation"])

        for w in all_kws:
            if w not in detail_tags and len(detail_tags) < 10:
                detail_tags.append(w)

        root_topic = rec.get("root_folder_name", "").strip()
        if root_topic and root_topic not in {"demo_十年混乱老资料库"} and len(root_topic) <= 18:
            folder_tag = f"目录:{root_topic}"
            if folder_tag not in detail_tags:
                detail_tags.insert(0, folder_tag)

        # 严禁不懂装懂：若无任何中盛/教育/建筑词命中，诚实标记为待视觉识别或通用素材
        needs_vision = False
        if has_arch_match:
            entity = entity or ("集团通用" if any(x in combined for x in ["制度", "考勤", "执照", "财务"]) else "中盛建筑")
            business = business or "设计规划-装饰设计"
            dept = dept or "设计部-方案策划"
            evidence = f"命中词：{'、'.join(all_kws[:5] or detail_tags[:3])}（来源：{'/'.join(all_srcs or ['目录上下文'])}）"
        else:
            entity = "未定主体(待确认)"
            business = f"通用视觉/外部素材" if general_hits else "未匹配建筑业务(待识别)"
            dept = "待分配部门"
            needs_vision = rec.get("has_thumb", False)
            if general_hits:
                evidence = f"识别为通用设计素材（{'、'.join(general_hits)}），未见建筑/学校业务词"
            else:
                evidence = "纯数字/哈希命名或无文本线索，建议点击「AI视觉看图」自动识别画面"

        doc_type = _detect_doc_type(rec["ext"], combined, has_arch_match)
        date_info = resolve_authentic_date(
            rec["filename"], rec.get("rel_path", rec.get("parent_folder", "")),
            rec.get("mtime_year", 0), rec.get("mtime_str", ""), doc_type,
        )
        year_str, era_str = date_info["dim5_year"], date_info["dim5_era"]

        # 保密红线判定
        redline_hits = [k for k in REDLINE_FINANCE_KEYWORDS if _has_keyword(k, combined)]
        hr_hits = [k for k in HIGH_SENSITIVE_HR_KEYWORDS if _has_keyword(k, combined)]
        cost_hits = [k for k in INTERNAL_COST_KEYWORDS if _has_keyword(k, combined)]

        if redline_hits or dept.startswith("财务部"):
            security = "🔴L4-财务红线拦截(禁入公共库/禁传AI)"
            entity = "集团通用"
            dept = "财务部-出纳与会计"
            business = "职能支撑-财务账目(隔离)"
            evidence = f"触发财务保密红线词：{'、'.join(redline_hits[:3] or ['财务账目'])}"
            needs_vision = False
        elif hr_hits:
            security = "🟠L3-行政高敏(仅授权人查阅/禁传海外)"
        elif cost_hits or doc_type == "06-造价预算清单":
            security = "🟡L2-内控保密(仅限国内WorkBuddy)"
        else:
            security = "🟢L1-全员共享(国内外AI通用)"

        # macOS 在移动硬盘上会留 ._IMG_1234.JPG 这类 AppleDouble 影子文件，以及 .DS_Store
        is_mac_meta = (
            fn_low.startswith("._")
            or fn_low in (".ds_store", "thumbs.db", "desktop.ini")
        )
        is_junk = (
            rec["ext"] in JUNK_EXTENSIONS
            or is_mac_meta
            or any(p.lower() in fn_low for p in JUNK_NAME_PATTERNS)
            or is_duplicate
        )
        if is_junk:
            quality = "🗑️建议清理(过程废稿/备份/重复文件)"
        elif has_arch_match and any(_has_keyword(k, combined) for k in ELITE_KEYWORDS) and (year_str.isdigit() and int(year_str) >= 2023):
            quality = "⭐S级-中标/完工精品(首批优先入库)"
        elif has_arch_match and any(_has_keyword(k, combined) for k in ["范本", "模板", "规范", "标准", "定稿", "中标"]):
            quality = "A级-定稿方案/标准模板"
        elif not has_arch_match and not security.startswith("🔴L4"):
            quality = "待识别确认"
        else:
            quality = "B级-常规历史留档"

        warnings = []
        if security.startswith("🔴L4"):
            warnings.append(f"触发财务红线词({','.join(redline_hits[:2] or ['财务账目'])})，已自动拦截")
        if is_duplicate:
            warnings.append(f"与 [{dup_of}] 内容完全重复")
        if rec["is_scanned_pdf"]:
            warnings.append("纯图片扫描件PDF，已渲染首页封面，建议开启AI看图或OCR")
        if rec["is_design_source"] and not rec["has_companion_preview"]:
            warnings.append("3D/CAD源文件缺少同目录JPG/PDF预览图")

        dept_prefix = dept.split("-")[0]
        if security.startswith("🔴L4"):
            target_dir = ARCHIVE_FOLDER_MAP["L4"]
        elif is_junk:
            target_dir = ARCHIVE_FOLDER_MAP["JUNK"]
        elif not has_arch_match:
            target_dir = ARCHIVE_FOLDER_MAP["UNCLASSIFIED"]
        elif quality.startswith("⭐S级") and era_str.startswith("近3年"):
            target_dir = ARCHIVE_FOLDER_MAP["ELITE_RECENT"]
        else:
            target_dir = ARCHIVE_FOLDER_MAP.get(dept_prefix, "02_设计部_模型与视觉资产库")

        if security.startswith("🔴L4"):
            confidence = 99
        elif has_arch_match:
            confidence = min(96, 62 + (s1 + s2 + s3) * 2)
        else:
            confidence = 35

        clean_stem = re.sub(r"[\s_]+", "_", os.path.splitext(rec["filename"])[0]).strip("_")
        suggested_name = f"{year_str}_{entity.split('(')[0]}_{dept_prefix}_{clean_stem}{rec['ext']}"

        results.append(enrich_record_fine_tags({
            "id": idx,
            "filename": rec["filename"],
            "suggested_name": suggested_name,
            "rel_path": rec["rel_path"],
            "abs_path": rec["abs_path"],
            "ext": rec["ext"],
            "fingerprint": fp,
            "has_thumb": rec.get("has_thumb", False),
            "needs_vision": needs_vision,
            "size_kb": round(rec["size_bytes"] / 1024, 1),
            "mtime_str": rec["mtime_str"],
            "dim1_entity": entity,
            "dim2_business": business,
            "dim3_dept": dept,
            "dim4_doctype": doc_type,
            "dim5_year": year_str,
            "dim5_month": date_info["dim5_month"],
            "dim5_era": era_str,
            "year_source": date_info["year_source"],
            "year_confidence": date_info["year_confidence"],
            "year_conflict": date_info["year_conflict"],
            "dim6_tags": detail_tags if detail_tags else ["待补充标签"],
            "dim7_quality": quality,
            "dim8_security": security,
            "target_dir": target_dir,
            "warnings": warnings,
            "evidence": evidence,
            "confidence": confidence,
            "match_reason": evidence.split("（")[0] if evidence else "本地八维词库规则识别",
            "snippet": rec["snippet"][:260],
        }))
    return results


def enhance_item_with_llm(item: dict, api_url: str, api_key: str, model_name: str, use_vision: bool = True) -> dict:
    """支持多模态看图识标签（自动压缩缩略图为 Base64 发送给支持视觉的大模型，严格阻断 L3/L4 敏感文件）"""
    if item["dim8_security"].startswith(("🔴L4", "🟠L3")):
        item["warnings"].append("安全门禁：高敏/财务文件已禁止外发AI接口")
        return item

    prompt_text = (
        "你是面向『国际学校与教育空间建筑设计公司（中盛建筑/维创文化/海芯科技）』的资深档案专家。\n"
        f"请结合文件信息（文件名:{item['filename']}，路径:{item['rel_path']}，摘录:{item['snippet']}）"
        "以及附带的画面封面（如有），精准识别内容并严格返回 JSON：\n"
        '{"entity":"中盛建筑|维创文化|海芯科技|外部设计素材",'
        '"business":"设计规划-装饰设计|设计规划-建筑设计|设计规划-景观设计|品牌宣传-标识设计|工程施工-文化建设|设备销售-海芯橱窗|通用视觉素材",'
        '"dept":"设计部-方案策划|设计部-3D设计(装饰/建筑)|设计部-品牌设计(VI/平面)|工程部-商务部(投标/供应商)|自媒体-摄影摄像与剪辑|外部参考库",'
        '"tags":["细化视觉或业态标签1","标签2","标签3","标签4"],'
        '"visual_summary":"35字内精准描述画面或文档内容"}'
    )

    user_content = [{"type": "text", "text": prompt_text}]
    if use_vision and item.get("has_thumb"):
        thumb_bytes = get_or_create_thumbnail(item)
        if thumb_bytes:
            b64 = base64.b64encode(thumb_bytes).decode("ascii")
            user_content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})

    payload = json.dumps({
        "model": model_name,
        "messages": [{"role": "user", "content": user_content if len(user_content) > 1 else prompt_text}],
        "temperature": 0.2,
    }).encode("utf-8")

    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", content, re.S)
        if m:
            parsed = json.loads(m.group(0))
            if parsed.get("entity"):
                item["dim1_entity"] = parsed["entity"]
            if parsed.get("business"):
                item["dim2_business"] = parsed["business"]
            if parsed.get("dept"):
                item["dim3_dept"] = parsed["dept"]
            for t in parsed.get("tags", []):
                if t and t not in item["dim6_tags"]:
                    item["dim6_tags"].append(t)
            if parsed.get("visual_summary"):
                item["snippet"] = f"AI视觉识别：{parsed['visual_summary']}"
                item["evidence"] = f"AI多模态看图识别（模型：{model_name}）"
                item["needs_vision"] = False
    return item
