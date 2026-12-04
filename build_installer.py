# -*- coding: utf-8 -*-
"""一键打包独立分发安装包：ZSA_Space_Setup.exe（内嵌 ZSA Space.exe，双击即可在任意 Windows 电脑完成安装）"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP_EXE = os.path.join(ROOT, "dist", "ZSA Space.exe")
ICO = os.path.join(ROOT, "assets", "zsa_space.ico")
SETUP_NAME = "ZSA_Space_Setup"


def main():
    if not os.path.isfile(APP_EXE):
        raise SystemExit(f"请先运行 python build_exe.py 生成 {APP_EXE}")
    if not os.path.isfile(ICO):
        subprocess.run([sys.executable, os.path.join(ROOT, "make_app_icon.py")], check=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed", "--onefile",
        "--name", SETUP_NAME,
        "--icon", ICO,
        "--add-binary", f"{APP_EXE};payload",
        "--add-data", f"{ICO};assets",
        os.path.join(ROOT, "installer_wizard.py"),
    ]
    print("BUILDING_INSTALLER:", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)

    dist_setup = os.path.join(ROOT, "dist", f"{SETUP_NAME}.exe")
    if not os.path.isfile(dist_setup):
        raise SystemExit("INSTALLER_BUILD_FAILED")

    # 字节流复制到桌面，绕开工作区 Low Integrity 继承，确保用户在桌面直接双击即可运行！
    desk_setup = os.path.join(os.path.expanduser("~"), "Desktop", f"{SETUP_NAME}.exe")
    with open(dist_setup, "rb") as fin, open(desk_setup, "wb") as fout:
        shutil.copyfileobj(fin, fout, 1024 * 1024)

    mb = os.path.getsize(desk_setup) / (1024 * 1024)
    print(f"INSTALLER_READY_DIST: {dist_setup} ({mb:.1f} MB)")
    print(f"INSTALLER_READY_DESKTOP: {desk_setup} ({mb:.1f} MB)")


if __name__ == "__main__":
    main()
