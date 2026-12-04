# -*- coding: utf-8 -*-
"""统一路径解析：同时兼容源码运行与 PyInstaller 独立 .exe 打包运行。"""
import os
import sys

IS_FROZEN = bool(getattr(sys, "frozen", False))

# 可写数据目录：macOS 打包版落盘 ~/Library/Application Support/ZSA Space（避开只读 .app 包）；Windows 落盘 .exe 同级目录
if IS_FROZEN and sys.platform == "darwin":
    APP_ROOT = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "ZSA Space")
    os.makedirs(APP_ROOT, exist_ok=True)
elif IS_FROZEN:
    APP_ROOT = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_ROOT = os.path.dirname(os.path.abspath(__file__))

# 只读内嵌资源目录：打包后位于 _MEIPASS，源码运行等同于 APP_ROOT
BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_ROOT)

STATIC_DIR = os.path.join(BUNDLE_DIR, "static")
ASSETS_DIR = os.path.join(BUNDLE_DIR, "assets")
OUTPUT_DIR = os.path.join(APP_ROOT, "output_exports")
THUMB_CACHE_DIR = os.path.join(APP_ROOT, ".thumb_cache")
PROFILES_FILE = os.path.join(APP_ROOT, "server_profiles.json")
KB_DB_PATH = os.path.join(APP_ROOT, "zsa_kb.db")
INGEST_STAGING_DIR = os.path.join(APP_ROOT, ".ingest_staging")
DEFAULT_SERVER_KB_ROOT = os.path.join(APP_ROOT, "中盛建筑_标准归档知识库")
