# -*- coding: utf-8 -*-
"""一键打包 ZSA Space 独立 Windows .exe 桌面客户端（单文件绿色版，免装 Python 双击即用）"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ICON_PATH = os.path.join(ROOT, "assets", "zsa_space.ico")


def main():
    if not os.path.isfile(ICON_PATH):
        subprocess.check_call([sys.executable, os.path.join(ROOT, "make_app_icon.py")])

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        "--name", "ZSA Space",
        "--icon", ICON_PATH,
        "--add-data", f"{os.path.join(ROOT, 'static')};static",
        "--add-data", f"{os.path.join(ROOT, 'assets')};assets",
        "--collect-all", "webview",
        "--collect-all", "pythonnet",
        "--collect-all", "clr_loader",
        "--hidden-import", "PIL._tkinter_finder",
        "--hidden-import", "pillow_heif",
        "--hidden-import", "openpyxl",
        "--hidden-import", "bottle",
        os.path.join(ROOT, "desktop_app.py"),
    ]
    print("BUILDING:", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT)
    out_exe = os.path.join(ROOT, "dist", "ZSA Space.exe")
    if os.path.isfile(out_exe):
        mb = os.path.getsize(out_exe) / (1024 * 1024)
        print(f"BUILD_SUCCESS: {out_exe} ({mb:.1f} MB)", flush=True)
        try:
            from install_desktop_shortcut import install_and_create_shortcut
            install_and_create_shortcut()
        except Exception as e:
            print(f"SHORTCUT_WARN: {e}", flush=True)
    else:
        raise SystemExit("BUILD_FAILED: output exe not found")


if __name__ == "__main__":
    main()
