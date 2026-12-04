# -*- coding: utf-8 -*-
r"""将打包好的 ZSA Space.exe 安装到标准用户程序目录 (%LOCALAPPDATA%\ZSA Space) 并在桌面创建快捷方式"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_EXE = os.path.join(ROOT, "dist", "ZSA Space.exe")
SRC_ICO = os.path.join(ROOT, "assets", "zsa_space.ico")


def install_and_create_shortcut() -> tuple:
    if not os.path.isfile(DIST_EXE):
        raise FileNotFoundError(f"未找到打包产物：{DIST_EXE}")

    local_app = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    install_dir = os.path.join(local_app, "ZSA Space")
    os.makedirs(install_dir, exist_ok=True)

    target_exe = os.path.join(install_dir, "ZSA Space.exe")
    target_ico = os.path.join(install_dir, "zsa_space.ico")

    # 用字节读写拷贝（避免保留低完整性安全描述符，确保标准中等完整性双击直启）
    with open(DIST_EXE, "rb") as rf, open(target_exe, "wb") as wf:
        shutil.copyfileobj(rf, wf, length=1024 * 1024)
    if os.path.isfile(SRC_ICO):
        with open(SRC_ICO, "rb") as rf, open(target_ico, "wb") as wf:
            shutil.copyfileobj(rf, wf)

    ps = (
        "$desk = [Environment]::GetFolderPath('Desktop'); "
        "$ws = New-Object -ComObject WScript.Shell; "
        "$lnkMain = Join-Path $desk 'ZSA Space.lnk'; "
        "$sc = $ws.CreateShortcut($lnkMain); "
        f"$sc.TargetPath = '{target_exe}'; "
        f"$sc.WorkingDirectory = '{install_dir}'; "
        f"$sc.IconLocation = '{target_ico if os.path.isfile(target_ico) else target_exe},0'; "
        "$sc.Description = 'ZSA Space · 中盛建筑智能知识空间桌面端'; "
        "$sc.Save(); "
        "$lnkDrop = Join-Path $desk 'ZSA 极速投递盒.lnk'; "
        "$sc2 = $ws.CreateShortcut($lnkDrop); "
        f"$sc2.TargetPath = '{target_exe}'; "
        "$sc2.Arguments = '--widget'; "
        f"$sc2.WorkingDirectory = '{install_dir}'; "
        f"$sc2.IconLocation = '{target_ico if os.path.isfile(target_ico) else target_exe},0'; "
        "$sc2.Description = 'ZSA 极速投递盒 · 悬浮桌面插件（拖入文件智能辨类自动归档）'; "
        "$sc2.Save(); "
        "Write-Output ($lnkMain + ' | ' + $lnkDrop)"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True, text=True, check=True,
    )
    lnk_path = (res.stdout or "").strip()
    print(f"INSTALLED_EXE: {target_exe}", flush=True)
    print(f"DESKTOP_SHORTCUT: {lnk_path}", flush=True)
    return target_exe, lnk_path


if __name__ == "__main__":
    install_and_create_shortcut()
