# -*- coding: utf-8 -*-
"""macOS 原生 .app 与 .dmg 安装包一键构建脚本（供 GitHub Actions 云端 Mac 或本机 Mac 执行）"""
import os
import platform
import plistlib
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "ZSA Space"
BUNDLE_ID = "com.zsa.space"
VERSION = "2.0.0"
PNG_1024 = os.path.join(ROOT, "assets", "zsa_space_1024.png")
ICNS_PATH = os.path.join(ROOT, "assets", "zsa_space.icns")


def build_icns() -> str:
    if not os.path.isfile(PNG_1024):
        subprocess.run([sys.executable, os.path.join(ROOT, "make_app_icon.py")], check=True)
    iconset = os.path.join(ROOT, "build", "zsa_space.iconset")
    shutil.rmtree(iconset, ignore_errors=True)
    os.makedirs(iconset, exist_ok=True)
    specs = [
        ("icon_16x16.png", 16), ("icon_16x16@2x.png", 32),
        ("icon_32x32.png", 32), ("icon_32x32@2x.png", 64),
        ("icon_128x128.png", 128), ("icon_128x128@2x.png", 256),
        ("icon_256x256.png", 256), ("icon_256x256@2x.png", 512),
        ("icon_512x512.png", 512), ("icon_512x512@2x.png", 1024),
    ]
    for fn, sz in specs:
        subprocess.run(["sips", "-z", str(sz), str(sz), PNG_1024, "--out", os.path.join(iconset, fn)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", ICNS_PATH], check=True)
    print(f"ICNS_READY: {ICNS_PATH}")
    return ICNS_PATH


def patch_info_plist(app_bundle: str):
    plist_path = os.path.join(app_bundle, "Contents", "Info.plist")
    if not os.path.isfile(plist_path):
        return
    with open(plist_path, "rb") as f:
        pl = plistlib.load(f)
    pl.update({
        "CFBundleDisplayName": APP_NAME,
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
        "NSLocalNetworkUsageDescription": "ZSA Space 需要访问局域网以连接公司 NAS / 知识库服务器。",
    })
    with open(plist_path, "wb") as f:
        plistlib.dump(pl, f)


def build_app_and_dmg() -> str:
    if sys.platform != "darwin":
        raise SystemExit("build_mac_dmg.py 必须在 macOS 环境运行（或通过 GitHub Actions 云端自动构建）")

    icns = build_icns()
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed", "--onedir",
        "--name", APP_NAME,
        "--icon", icns,
        "--osx-bundle-identifier", BUNDLE_ID,
        "--add-data", f"{os.path.join(ROOT, 'static')}:static",
        "--add-data", f"{os.path.join(ROOT, 'assets')}:assets",
        "--collect-all", "webview",
        "--hidden-import", "pillow_heif",
        "--hidden-import", "openpyxl",
        "--hidden-import", "bottle",
        os.path.join(ROOT, "desktop_app.py"),
    ]
    print("BUILDING_MAC_APP:", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)

    app_bundle = os.path.join(ROOT, "dist", f"{APP_NAME}.app")
    if not os.path.isdir(app_bundle):
        raise SystemExit(f"APP_BUNDLE_MISSING: {app_bundle}")

    patch_info_plist(app_bundle)
    # Apple Silicon 要求二进制具备有效签名（ad-hoc 签名可满足本机/右键打开运行）
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app_bundle], check=False)

    arch = "AppleSilicon_M" if platform.machine().lower() in ("arm64", "aarch64") else "Intel_x64"
    dmg_stage = os.path.join(ROOT, "build", "dmg_stage")
    shutil.rmtree(dmg_stage, ignore_errors=True)
    os.makedirs(dmg_stage, exist_ok=True)
    shutil.copytree(app_bundle, os.path.join(dmg_stage, f"{APP_NAME}.app"), symlinks=True)
    os.symlink("/Applications", os.path.join(dmg_stage, "Applications"))

    readme = os.path.join(dmg_stage, "首次打开说明.txt")
    with open(readme, "w", encoding="utf-8") as f:
        f.write(
            "ZSA Space · 智能知识空间工作台（macOS 安装说明）\n"
            "=================================================\n\n"
            "1. 请将左侧「ZSA Space.app」拖入右侧「Applications（应用程序）」文件夹完成安装。\n"
            "2. 首次打开若 macOS 提示「无法验证开发者 / 已损坏」：\n"
            "   方法一：在应用程序中「右键点击 ZSA Space → 打开 → 仍要打开」；\n"
            "   方法二：打开「终端」粘贴运行以下一行命令后即可正常双击启动：\n"
            '   xattr -cr "/Applications/ZSA Space.app"\n'
        )

    out_dmg = os.path.join(ROOT, "dist", f"ZSA_Space_macOS_{arch}.dmg")
    if os.path.exists(out_dmg):
        os.remove(out_dmg)
    subprocess.run([
        "hdiutil", "create",
        "-volname", APP_NAME,
        "-srcfolder", dmg_stage,
        "-ov", "-format", "UDZO",
        out_dmg,
    ], check=True)
    mb = os.path.getsize(out_dmg) / (1024 * 1024)
    print(f"MAC_DMG_READY: {out_dmg} ({mb:.1f} MB)")
    return out_dmg


if __name__ == "__main__":
    build_app_and_dmg()
