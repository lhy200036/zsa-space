# -*- coding: utf-8 -*-
"""多模态 AI 视觉看图与文档补标模块（支持图片/PPT封面 Base64 视觉识别 + 纯文本自动降级）"""

import base64
import json
import re
import urllib.error
import urllib.request
from thumbnail_service import get_or_create_thumbnail


def _call_chat_api(api_url: str, api_key: str, payload: dict) -> str:
    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=28) as resp:
        res_json = json.loads(resp.read().decode("utf-8"))
        return res_json["choices"][0]["message"]["content"]


def enhance_item_with_llm(item: dict, api_url: str, api_key: str, model_name: str) -> dict:
    """对单条档案执行视觉看图/语义补标；严禁外发 L3/L4 保密文件"""
    if item["dim8_security"].startswith(("🔴L4", "🟠L3")):
        if "安全门禁生效" not in " ".join(item.get("warnings", [])):
            item.setdefault("warnings", []).append("安全门禁生效：高敏/财务文件已禁止外发AI接口")
        return item

    sys_prompt = (
        "你是面向国际学校教育与建筑空间设计集团（含中盛建筑、维创文化、海芯科技）的资深档案官。"
        "请真实观察画面或文本，切勿编造不存在的建筑信息。若画面是人物设定、插画、服饰或通用素材，请如实标注。"
        "严格返回 JSON："
        '{"entity":"中盛建筑/维创文化/海芯科技/集团通用/视觉创意资产",'
        '"business":"具体板块或素材类别","dept":"建议归口部门",'
        '"extra_tags":["精准标签1","精准标签2","精准标签3","精准标签4"],'
        '"ai_summary":"35字内真实画面或文档内容描述"}'
    )
    user_text = (
        f"文件名: {item['filename']}\n相对路径: {item['rel_path']}\n"
        f"现有摘要: {item.get('snippet', '')}"
    )

    thumb_bytes = get_or_create_thumbnail(item) if item.get("has_thumb") else None
    raw_reply = ""

    if thumb_bytes:
        b64_str = base64.b64encode(thumb_bytes).decode("ascii")
        vision_payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_text},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_str}"}},
                    ],
                },
            ],
            "temperature": 0.2,
        }
        try:
            raw_reply = _call_chat_api(api_url, api_key, vision_payload)
        except urllib.error.HTTPError:
            raw_reply = ""

    if not raw_reply:
        text_payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.2,
        }
        raw_reply = _call_chat_api(api_url, api_key, text_payload)

    m = re.search(r"\{.*\}", raw_reply, re.S)
    if m:
        parsed = json.loads(m.group(0))
        if item.get("dim1_entity") == "待定归属" and parsed.get("entity"):
            item["dim1_entity"] = parsed["entity"]
        if "待" in item.get("dim2_business", "") and parsed.get("business"):
            item["dim2_business"] = parsed["business"]
        if item.get("dim3_dept", "").startswith("待分配") and parsed.get("dept"):
            item["dim3_dept"] = parsed["dept"]
        clean_tags = [t for t in item.get("dim6_tags", []) if t != "待补充标签"]
        for t in parsed.get("extra_tags", []):
            if t and t not in clean_tags:
                clean_tags.append(t)
        item["dim6_tags"] = clean_tags[:12]
        if parsed.get("ai_summary"):
            item["snippet"] = f"【AI视觉/语义识别】{parsed['ai_summary']} | " + item.get("snippet", "")
        item["match_reason"] = f"识别依据：多模态 AI ({model_name}) 实测识别"
        item["confidence"] = 94
        item["needs_vision"] = False
        item["warnings"] = [w for w in item.get("warnings", []) if "文件名不含建筑" not in w]
    return item
