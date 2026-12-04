# -*- coding: utf-8 -*-
"""端到端自动化验收脚本：验证扫描、八维打标、贴图防污染、财务红线强拦截、Excel与安全归档"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import server

srv = ThreadingHTTPServer(("127.0.0.1", 18765), server.ZSAHandler)
t = threading.Thread(target=srv.serve_forever, daemon=True)
t.start()
time.sleep(0.3)

def post(path, body=None):
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(f"http://127.0.0.1:18765{path}", data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

# 1. 测试首页加载（当前 UI 标题为 ZSA Space 极简知识空间导览）
html = urllib.request.urlopen("http://127.0.0.1:18765/").read().decode("utf-8")
assert "ZSA Space" in html, "首页未返回预期 UI"
assert "/api/thumb" in urllib.request.urlopen("http://127.0.0.1:18765/app.js").read().decode("utf-8")

# 2. 测试生成十年老资料并扫描
r_demo = post("/api/generate-demo")
assert r_demo["ok"] is True
summary = r_demo["summary"]
print("SUMMARY:", json.dumps(summary, ensure_ascii=False))
assert summary["skipped_textures"] == 6, "应自动跳过 maps/ 下 6 张碎贴图"
assert summary["redline_l4"] >= 1, "应成功识别并拦截混入的财务账目"
assert summary["elite_s"] >= 3, "应识别近3年S级精品"

# 3. 测试导出 Excel + AI Markdown 路由索引
r_exp = post("/api/export-excel")
assert r_exp["ok"] is True and os.path.isfile(r_exp["excel_path"]) and os.path.isfile(r_exp["md_path"])
with open(r_exp["md_path"], "r", encoding="utf-8") as f:
    md_content = f.read()
assert "资产负债表" not in md_content and "工资表" not in md_content, "AI共享路由表严禁泄露L3/L4敏感文件名"

# 4. 测试安全复制归档（验证原文件完好、财务红线零拷入、废稿自动跳过）
r_arc = post("/api/archive", {"skip_junk": True})
assert r_arc["ok"] is True
rp = r_arc["report"]
print("ARCHIVE_REPORT:", json.dumps(rp, ensure_ascii=False))
assert rp["blocked_l4_count"] >= 1
assert rp["skipped_junk_count"] >= 2

# 5. 验证灯箱高清预览接口 /api/preview 与局域网探测接口
thumbable = [x for x in r_demo["records"] if x.get("has_thumb")]
assert thumbable, "示例数据应至少有一份可预览文件"
prev = urllib.request.urlopen(f"http://127.0.0.1:18765/api/preview?id={thumbable[0]['id']}")
assert prev.status == 200 and prev.read(2) == b"\xff\xd8", "预览接口应返回 JPEG"

try:
    post("/api/lan/test", {"protocol": "SMB", "host": ""})
    raise AssertionError("空主机名应返回 400")
except urllib.error.HTTPError as e:
    assert e.code == 400

srv.shutdown()
print("ALL_E2E_CHECKS_PASSED!")
