# -*- coding: utf-8 -*-
"""局域网 / NAS / 远程服务器知识库连接器与标准协议预留接口（支持 SMB共享挂载、WebDAV、远程API网关）"""

import base64
import json
import os
import socket
import subprocess
import time
import urllib.request
from runtime_paths import APP_ROOT

CONFIG_PATH = os.path.join(APP_ROOT, ".lan_server_config.json")
SESSION_SECRET = {"password": ""}


def load_lan_config() -> dict:
    default_cfg = {
        "protocol": "smb",
        "host": "",
        "port": "445",
        "share_path": "",
        "username": "",
        "has_password": False,
        "connected": False,
        "mounted_path": "",
    }
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            default_cfg.update(saved)
        except Exception:
            pass
    default_cfg["has_password"] = bool(SESSION_SECRET.get("password"))
    return default_cfg


def save_lan_config(cfg: dict) -> dict:
    pw = cfg.get("password", "")
    if pw and pw != "********":
        SESSION_SECRET["password"] = pw
    safe_store = {
        "protocol": (cfg.get("protocol") or "smb").strip(),
        "host": (cfg.get("host") or "").strip(),
        "port": str(cfg.get("port") or "445").strip(),
        "share_path": (cfg.get("share_path") or "").strip(),
        "username": (cfg.get("username") or "").strip(),
        "connected": bool(cfg.get("connected", False)),
        "mounted_path": cfg.get("mounted_path") or "",
    }
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_store, f, ensure_ascii=False, indent=2)
    safe_store["has_password"] = bool(SESSION_SECRET.get("password"))
    return safe_store


def _tcp_probe(host: str, port: int, timeout: float = 3.0):
    t0 = time.perf_counter()
    with socket.create_connection((host, port), timeout=timeout):
        return round((time.perf_counter() - t0) * 1000, 1)


def test_lan_connection(cfg: dict) -> dict:
    """探测局域网/远程服务器端口连通性与管理员认证握手"""
    proto = (cfg.get("protocol") or "smb").lower()
    host = (cfg.get("host") or "").strip().replace("\\\\", "").split("/")[0]
    if not host:
        return {"ok": False, "error": "请填写局域网服务器 IP 或主机地址（如 192.168.1.100）"}

    default_port = 445 if proto == "smb" else (5005 if proto == "webdav" else 8000)
    port = int(cfg.get("port") or default_port)
    user = (cfg.get("username") or "").strip()
    pw = cfg.get("password")
    if pw == "********" or not pw:
        pw = SESSION_SECRET.get("password", "")

    try:
        latency_ms = _tcp_probe(host, port)
    except Exception as e:
        return {"ok": False, "error": f"无法连通 {host}:{port}（请确认同处局域网且端口已开放）：{e}"}

    if proto in ("webdav", "rest_api"):
        scheme = "https" if port == 443 else "http"
        sub = "/" + (cfg.get("share_path") or "").lstrip("/")
        url = f"{scheme}://{host}:{port}{sub}"
        headers = {}
        if proto == "webdav" and user:
            token = base64.b64encode(f"{user}:{pw}".encode("utf-8")).decode("ascii")
            headers["Authorization"] = f"Basic {token}"
        elif proto == "rest_api" and pw:
            headers["Authorization"] = f"Bearer {pw}"
        method = "OPTIONS" if proto == "webdav" else "GET"
        try:
            req = urllib.request.Request(url, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=5) as resp:
                return {"ok": True, "latency_ms": latency_ms, "message": f"服务器握手成功 (HTTP {resp.status} · {latency_ms}ms)"}
        except urllib.error.HTTPError as he:
            if he.code in (401, 403):
                return {"ok": False, "error": f"端口已通({latency_ms}ms)，但管理员账号或密码/Token认证未通过 (HTTP {he.code})"}
            return {"ok": True, "latency_ms": latency_ms, "message": f"网关在线可达 ({latency_ms}ms · 状态码 {he.code})"}
        except Exception:
            pass

    return {"ok": True, "latency_ms": latency_ms, "message": f"局域网服务器 {host}:{port} 在线可达（延迟 {latency_ms}ms）"}


def connect_and_resolve_lan_folder(cfg: dict) -> dict:
    """认证挂载局域网 SMB/UNC 共享目录并返回可直接扫描的知识库路径（同时预留 WebDAV/API 同步钩子）"""
    proto = (cfg.get("protocol") or "smb").lower()
    host = (cfg.get("host") or "").strip().strip("\\/")
    share = (cfg.get("share_path") or "").strip().strip("\\/").replace("/", "\\")
    user = (cfg.get("username") or "").strip()
    pw = cfg.get("password")
    if pw == "********" or not pw:
        pw = SESSION_SECRET.get("password", "")

    if proto != "smb":
        probe = test_lan_connection(cfg)
        if not probe["ok"]:
            return probe
        cfg["connected"] = True
        saved = save_lan_config(cfg)
        return {
            "ok": True,
            "mode": "remote_gateway",
            "config": saved,
            "message": f"已保存并打通 {proto.upper()} 远程知识库接口（{probe['message']}），后续同步适配器已就绪",
        }

    if not host or not share:
        return {"ok": False, "error": "SMB 局域网模式请填写「服务器 IP」与「共享文件夹名」（如 ZSA_KB\\历史资料）"}

    parts = share.split("\\")
    share_root = f"\\\\{host}\\{parts[0]}"
    full_unc = f"\\\\{host}\\{share}"

    if not os.path.isdir(full_unc) and user:
        cmd = ["net", "use", share_root, pw, f"/user:{user}", "/persistent:no"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 and not os.path.isdir(full_unc):
            err_txt = (res.stderr or res.stdout or "认证或共享名有误").strip()
            return {"ok": False, "error": f"局域网共享认证失败：{err_txt}"}

    if not os.path.isdir(full_unc):
        return {"ok": False, "error": f"无法访问共享目录 {full_unc}，请检查共享名或管理员权限"}

    cfg["connected"] = True
    cfg["mounted_path"] = full_unc
    saved = save_lan_config(cfg)
    return {"ok": True, "mode": "smb_mounted", "folder": full_unc, "config": saved, "message": f"已成功连接局域网知识库：{full_unc}"}
