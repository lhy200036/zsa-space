# -*- coding: utf-8 -*-
"""端到端自动化验收脚本：验证扫描、八维打标、贴图防污染、财务红线强拦截、Excel与安全归档

CI 友好：每步打印耗时；任何一步卡死 120s 会 dump 全部线程调用栈再退出，
避免云端日志里只剩一句「urlopen error timed out」而无从定位。
"""
import faulthandler
import json
import os
import threading
import time
import urllib.error
import urllib.request

import server

PORT = 18765
BASE_URL = f"http://127.0.0.1:{PORT}"
T0 = time.time()

faulthandler.enable()
faulthandler.dump_traceback_later(120, exit=True)


def step(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


# 统一用 server.ZSAHTTPServer：它重写了 server_bind，跳过 macOS 上会阻塞数十秒的 getfqdn 反查
srv = server.ZSAHTTPServer(("127.0.0.1", PORT), server.ZSAHandler)
t = threading.Thread(target=srv.serve_forever, daemon=True)
t.start()


def wait_ready(timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(BASE_URL + "/api/ping", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError(f"本地服务 {timeout:.0f}s 内未就绪")


def post(path: str, body=None, timeout: float = 60) -> dict:
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + path, data=data,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        raise AssertionError(f"POST {path} 返回 HTTP {e.code}：{detail}") from None
    except urllib.error.URLError as e:
        raise AssertionError(f"POST {path} 请求失败（{e.reason}），服务端 {timeout:.0f}s 内未响应") from None
    return json.loads(raw)


wait_ready()
step("服务就绪")

# 1. 测试首页加载（当前 UI 标题为 ZSA Space 极简知识空间导览）
html = urllib.request.urlopen(BASE_URL + "/").read().decode("utf-8")
assert "ZSA Space" in html, "首页未返回预期 UI"
assert "/api/thumb" in urllib.request.urlopen(BASE_URL + "/app.js").read().decode("utf-8")
step("1/5 首页与静态资源 OK")

# 2. 测试生成十年老资料并扫描
r_demo = post("/api/generate-demo")
assert r_demo["ok"] is True
summary = r_demo["summary"]
print("SUMMARY:", json.dumps(summary, ensure_ascii=False), flush=True)
assert summary["skipped_textures"] == 6, "应自动跳过 maps/ 下 6 张碎贴图"
assert summary["redline_l4"] >= 1, "应成功识别并拦截混入的财务账目"
assert summary["elite_s"] >= 3, "应识别近3年S级精品"
step("2/5 示例资料生成与八维打标 OK")

# 3. 测试导出 Excel + AI Markdown 路由索引
r_exp = post("/api/export-excel")
assert r_exp["ok"] is True and os.path.isfile(r_exp["excel_path"]) and os.path.isfile(r_exp["md_path"])
with open(r_exp["md_path"], "r", encoding="utf-8") as f:
    md_content = f.read()
assert "资产负债表" not in md_content and "工资表" not in md_content, "AI共享路由表严禁泄露L3/L4敏感文件名"
step("3/5 Excel 与 AI 路由表导出 OK")

# 4. 测试安全复制归档（验证原文件完好、财务红线零拷入、废稿自动跳过）
r_arc = post("/api/archive", {"skip_junk": True})
assert r_arc["ok"] is True
rp = r_arc["report"]
print("ARCHIVE_REPORT:", json.dumps(rp, ensure_ascii=False), flush=True)
assert rp["blocked_l4_count"] >= 1
assert rp["skipped_junk_count"] >= 2
step("4/5 安全归档 OK")

# 5. 验证灯箱高清预览接口 /api/preview 与局域网探测接口
thumbable = [x for x in r_demo["records"] if x.get("has_thumb")]
assert thumbable, "示例数据应至少有一份可预览文件"
prev = urllib.request.urlopen(f"{BASE_URL}/api/preview?id={thumbable[0]['id']}")
assert prev.status == 200 and prev.read(2) == b"\xff\xd8", "预览接口应返回 JPEG"

_lan_req = urllib.request.Request(
    BASE_URL + "/api/lan/test", data=json.dumps({"protocol": "SMB", "host": ""}).encode("utf-8"),
    headers={"Content-Type": "application/json"}, method="POST",
)
try:
    urllib.request.urlopen(_lan_req, timeout=60)
    raise AssertionError("空主机名应返回 400")
except urllib.error.HTTPError as e:
    assert e.code == 400, f"空主机名应返回 400，实际返回 {e.code}"
step("5/5 灯箱预览与局域网探测 OK")

faulthandler.cancel_dump_traceback_later()
srv.shutdown()
print(f"ALL_E2E_CHECKS_PASSED! 总耗时 {time.time() - T0:.1f}s", flush=True)
