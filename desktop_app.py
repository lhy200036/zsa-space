# -*- coding: utf-8 -*-
"""ZSA Space · Windows 原生桌面客户端宿主（pywebview Edge WebView2 + 本地嵌入服务）"""
import ctypes
import os
import sys
import threading
import time
import traceback
from http.server import ThreadingHTTPServer

import webview

import server
from runtime_paths import APP_ROOT, ASSETS_DIR, STATIC_DIR

WINDOW_TITLE = "ZSA Space"


def _apply_windows_dark_titlebar(title: str) -> None:
    """在 Windows 10/11 上为原生标题栏开启沉浸暗色模式，与深空液态玻璃无缝融合"""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
        hwnd = 0
        for _ in range(25):
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                break
            time.sleep(0.08)
        if not hwnd:
            return
        dark = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10 20H1+)
            dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark))
    except Exception:
        pass


def _start_embedded_server():
    os.makedirs(STATIC_DIR, exist_ok=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.ZSAHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def main():
    httpd, port = _start_embedded_server()
    is_widget = "--widget" in sys.argv
    smoke = "--smoke-test" in sys.argv
    drop_args = [a for a in sys.argv[1:] if not a.startswith("--") and os.path.exists(a)]
    if is_widget:
        import json as _json, urllib.parse as _up
        q = f"?paths={_up.quote(_json.dumps(drop_args, ensure_ascii=False))}" if drop_args else ""
        url = f"http://127.0.0.1:{port}/widget.html{q}"
        win_title = "ZSA 极速投递盒"
    else:
        url = f"http://127.0.0.1:{port}/"
        win_title = WINDOW_TITLE
    icon_path = os.path.join(ASSETS_DIR, "zsa_space.ico")
    win_holder = {"win": None}

    def _native_folder_picker() -> str:
        win = win_holder["win"]
        if not win:
            return ""
        dlg_type = getattr(getattr(webview, "FileDialog", None), "FOLDER", getattr(webview, "FOLDER_DIALOG", 20))
        res = win.create_file_dialog(dlg_type)
        if not res:
            return ""
        return str(res[0]).strip()

    def _native_files_picker() -> list:
        win = win_holder["win"]
        if not win:
            return []
        dlg_type = getattr(getattr(webview, "FileDialog", None), "OPEN", getattr(webview, "OPEN_DIALOG", 10))
        res = win.create_file_dialog(dlg_type, allow_multiple=True)
        return [str(p).strip() for p in (res or []) if str(p).strip()]

    server.CUSTOM_FOLDER_PICKER = _native_folder_picker
    server.CUSTOM_FILES_PICKER = _native_files_picker

    win = webview.create_window(
        title=win_title,
        url=url,
        width=390 if is_widget else 1420,
        height=520 if is_widget else 880,
        min_size=(340, 380) if is_widget else (1024, 660),
        resizable=True,
        on_top=is_widget,
        background_color="#07090f",
    )
    win_holder["win"] = win

    def _on_shown():
        threading.Thread(target=_apply_windows_dark_titlebar, args=(win_title,), daemon=True).start()
        if is_widget:
            try:
                from webview.dom import DOMEventHandler
                def _on_drop(e):
                    files = (e.get("dataTransfer") or {}).get("files") or []
                    paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
                    if paths:
                        import json as _j
                        win.evaluate_js(f"window.onNativeDropPaths && window.onNativeDropPaths({_j.dumps(paths, ensure_ascii=False)})")
                win.dom.document.events.drop += DOMEventHandler(_on_drop, True, True)
            except Exception:
                pass

    try:
        win.events.shown += _on_shown
    except Exception:
        pass

    def _smoke_runner():
        time.sleep(2.2)
        try:
            title = win.evaluate_js("document.title")
            with open(os.path.join(APP_ROOT, ".smoke_ok"), "w", encoding="utf-8") as f:
                f.write(f"OK:{title}@{url}\n")
        except Exception:
            with open(os.path.join(APP_ROOT, "ZSA_Space_error.log"), "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        finally:
            win.destroy()

    try:
        storage_dir = os.path.join(APP_ROOT, ".webview_cache")
        os.makedirs(storage_dir, exist_ok=True)
        start_kwargs = {
            "gui": "cocoa" if sys.platform == "darwin" else ("edgechromium" if sys.platform == "win32" else None),
            "private_mode": False,
            "storage_path": storage_dir,
        }
        if start_kwargs["gui"] is None:
            start_kwargs.pop("gui")
        if sys.platform != "darwin" and os.path.isfile(icon_path):
            start_kwargs["icon"] = icon_path
        if smoke:
            start_kwargs["func"] = _smoke_runner
        webview.start(**start_kwargs)
    except Exception:
        with open(os.path.join(APP_ROOT, "ZSA_Space_error.log"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise
    finally:
        server.CUSTOM_FOLDER_PICKER = None
        server.CUSTOM_FILES_PICKER = None
        try:
            httpd.shutdown()
            httpd.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        with open(os.path.join(APP_ROOT, "ZSA_Space_error.log"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        sys.exit(1)
