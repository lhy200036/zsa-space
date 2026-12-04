# -*- coding: utf-8 -*-
"""局域网 NAS / Windows 文件服务器 (SMB) / WebDAV / 远程知识库 API 连接与预留适配器"""

import base64
import json
import os
import socket
import subprocess
import urllib.request
from datetime import datetime

from runtime_paths import PROFILES_FILE


def _tcp_ping(host: str, port: int, timeout: float = 3.0) -> tuple:
    """探测局域网/远程主机端口连通性"""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True, f"成功连通 {host}:{port}"
    except Exception as e:
        return False, f"无法连接 {host}:{port}（{type(e).__name__}: {e}）"


def test_and_connect_smb(host: str, share_path: str, username: str = "", password: str = "", port: int = 445) -> dict:
    """
    真实连接局域网群晖/威联通 NAS 或 Windows 共享服务器 (SMB/CIFS)
    示例: host='192.168.1.200', share_path='ZSA_资料库/设计部'
    """
    host = host.strip().lstrip("\\/")
    clean_share = share_path.strip().strip("\\/").replace("/", "\\")
    if not host or not clean_share:
        return {"ok": False, "error": "请填写局域网服务器 IP 与共享文件夹名称（如 ZSA_Archive）"}

    ok_tcp, tcp_msg = _tcp_ping(host, port or 445)
    if not ok_tcp:
        return {"ok": False, "error": f"局域网 SMB 端口未响应：{tcp_msg}。请确认服务器已开机且在同一局域网。"}

    parts = clean_share.split("\\", 1)
    unc_root = f"\\\\{host}\\{parts[0]}"
    unc_full = f"\\\\{host}\\{clean_share}"

    # 若提供了管理员账号密码，调用 Windows 原生 net use 建立认证会话（参数列表调用防注入）
    if username.strip():
        subprocess.run(["net", "use", unc_root, "/delete", "/y"], capture_output=True, text=True)
        cmd = ["net", "use", unc_root]
        if password:
            cmd.append(password)
        cmd.append(f"/user:{username.strip()}")
        cmd.append("/persistent:no")
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 and not os.path.isdir(unc_full):
            err_txt = (res.stderr or res.stdout or "认证被拒绝").strip()
            return {"ok": False, "error": f"SMB 账号认证失败：{err_txt}"}

    if os.path.isdir(unc_full):
        return {
            "ok": True,
            "protocol": "SMB",
            "mounted_path": unc_full,
            "message": f"已成功接入局域网服务器共享目录：{unc_full}",
        }
    return {"ok": False, "error": f"服务器 {host} 在线，但未找到共享目录 [{unc_full}]，请核对共享路径或读取权限。"}


def test_webdav(endpoint_url: str, username: str = "", password: str = "") -> dict:
    """连接私有云 / 群晖 WebDAV / Nextcloud 知识库接口（发送标准 PROPFIND 探测）"""
    url = endpoint_url.strip()
    if not url.startswith(("http://", "https://")):
        url = "http://" + url
    headers = {"Depth": "0"}
    if username:
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {token}"
    req = urllib.request.Request(url, headers=headers, method="PROPFIND")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return {
                "ok": resp.status in (200, 207),
                "protocol": "WebDAV",
                "mounted_path": url,
                "message": f"WebDAV 知识库连通正常 (HTTP {resp.status})，可推送索引与归档包。",
            }
    except Exception as e:
        return {"ok": False, "error": f"WebDAV 连接失败：{e}"}


def test_kb_api(endpoint_url: str, api_key: str = "") -> dict:
    """
    预留远程 AI 知识库平台（如 Dify / FastGPT / MaxKB / 飞书自建知识库网关）同步接口适配器
    后续只需对接目标平台的文档上传 Endpoint 即可一键把八维标签+文件推入向量库
    """
    url = endpoint_url.strip()
    if not url.startswith(("http://", "https://")):
        url = "http://" + url
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return {
                "ok": True,
                "protocol": "KB_API",
                "mounted_path": url,
                "message": f"远程知识库网关响应正常 (HTTP {resp.status})，同步通道就绪。",
            }
    except Exception as e:
        return {"ok": False, "error": f"知识库 API 探测未通过：{e}"}


def connect_remote_source(cfg: dict) -> dict:
    proto = (cfg.get("protocol") or "SMB").upper()
    host = (cfg.get("host") or "").strip()
    share_path = (cfg.get("share_path") or "").strip()
    username = (cfg.get("username") or "").strip()
    password = cfg.get("password") or ""
    port = int(cfg.get("port") or (445 if proto == "SMB" else (5005 if proto == "WEBDAV" else 80)))

    if proto == "SMB":
        return test_and_connect_smb(host, share_path, username, password, port)
    if proto == "WEBDAV":
        full_url = host if "://" in host else f"http://{host}:{port}/{share_path.lstrip('/')}"
        return test_webdav(full_url, username, password)
    if proto == "SFTP":
        ok, msg = _tcp_ping(host, port or 22)
        return {"ok": ok, "protocol": "SFTP", "mounted_path": f"sftp://{host}:{port}/{share_path}", "message": msg if ok else "", "error": "" if ok else msg}
    return test_kb_api(host, password)


def probe_remote_source(cfg: dict) -> dict:
    """轻量连通性探测：只测端口/握手，不建立持久会话、不写档案（供前端「测试连通性」按钮使用）"""
    proto = (cfg.get("protocol") or "SMB").upper()
    host = (cfg.get("host") or "").strip().lstrip("\\/")
    share_path = (cfg.get("share_path") or "").strip()
    username = (cfg.get("username") or "").strip()
    password = cfg.get("password") or ""
    if not host:
        return {"ok": False, "error": "请填写服务器 IP 或主机地址"}
    try:
        port = int(cfg.get("port") or (445 if proto == "SMB" else (5005 if proto == "WEBDAV" else 80)))
    except (TypeError, ValueError):
        return {"ok": False, "error": "端口号必须是数字"}

    if proto == "SMB":
        ok, msg = _tcp_ping(host, port)
        if not ok:
            return {"ok": False, "error": f"局域网 SMB 端口未响应：{msg}"}
        if share_path:
            unc_full = f"\\\\{host}\\{share_path.strip('\\/').replace('/', chr(92))}"
            if os.path.isdir(unc_full):
                return {"ok": True, "message": f"SMB 端口连通，且可直接访问共享目录 {unc_full}"}
        return {"ok": True, "message": f"SMB 端口连通（{msg}），填入正确账号后点「连接并读取知识库」"}
    if proto == "WEBDAV":
        url = host if "://" in host else f"http://{host}:{port}/{share_path.lstrip('/')}"
        r = test_webdav(url, username, password)
        return {"ok": r.get("ok", False), "message": r.get("message", ""), "error": r.get("error", "")}
    if proto == "SFTP":
        ok, msg = _tcp_ping(host, port or 22)
        return {"ok": ok, "message": msg if ok else "", "error": "" if ok else msg}
    r = test_kb_api(host if "://" in host else f"http://{host}:{port}/{share_path.lstrip('/')}", password)
    return {"ok": r.get("ok", False), "message": r.get("message", ""), "error": r.get("error", "")}


def load_saved_profiles() -> list:
    if not os.path.isfile(PROFILES_FILE):
        return []
    try:
        with open(PROFILES_FILE, "r", encoding="utf-8") as f:
            items = json.load(f)
        for it in items:
            it.pop("password", None)  # 返回前端时脱敏密码
        return items
    except Exception:
        return []


def save_connection_profile(cfg: dict) -> list:
    items = []
    if os.path.isfile(PROFILES_FILE):
        try:
            with open(PROFILES_FILE, "r", encoding="utf-8") as f:
                items = json.load(f)
        except Exception:
            items = []
    entry = {
        "name": (cfg.get("name") or f"{cfg.get('protocol', 'SMB')}://{cfg.get('host', '')}").strip(),
        "protocol": cfg.get("protocol", "SMB"),
        "host": cfg.get("host", ""),
        "port": cfg.get("port", 445),
        "share_path": cfg.get("share_path", ""),
        "username": cfg.get("username", ""),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    items = [x for x in items if x.get("name") != entry["name"]]
    items.insert(0, entry)
    with open(PROFILES_FILE, "w", encoding="utf-8") as f:
        json.dump(items[:10], f, ensure_ascii=False, indent=2)
    return load_saved_profiles()
