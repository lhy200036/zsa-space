# -*- coding: utf-8 -*-
"""启动引导器：检查 Python 版本与依赖 → 缺少则自动安装 → 调用 server.py 启动本地服务。

用法：
    python launcher.py            # 正常启动（默认 8765 端口，自动打开浏览器）
    python launcher.py 9000       # 指定端口启动
    python launcher.py --check    # 只做环境自检并输出报告，不启动服务
"""

import os
import subprocess
import sys
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE_DIR, "启动日志.txt")
REQUIRED = [("openpyxl", "openpyxl"), ("PIL", "pillow")]
OPTIONAL = [
    ("fitz", "PyMuPDF", "PDF 首页封面渲染"),
    ("pypdf", "pypdf", "纯文本 PDF 解析回退"),
    ("pillow_heif", "pillow-heif", "iPhone HEIC 照片封面"),
]

_lines = []


def log(msg: str = "") -> None:
    _lines.append(msg)
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"), flush=True)


def flush_log() -> None:
    try:
        with open(LOG_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(_lines) + "\n")
    except OSError:
        pass


def check_python() -> bool:
    v = sys.version_info
    log(f"[1/4] Python 版本：{sys.version.splitlines()[0]}")
    log(f"      解释器路径：{sys.executable}")
    if v < (3, 9):
        log("      ❌ 版本过低，需要 Python 3.9 或更高版本（建议 3.10~3.13）")
        return False
    log("      ✅ 版本满足要求")
    return True


def _installed(mod_name: str) -> bool:
    try:
        __import__(mod_name)
        return True
    except Exception:
        return False


def check_deps(auto_install: bool) -> bool:
    missing = []
    for mod, pip_name in REQUIRED:
        if _installed(mod):
            log(f"      ✅ 必需依赖 {pip_name} 已安装")
        else:
            log(f"      ⚠️ 缺少必需依赖 {pip_name}")
            missing.append(pip_name)
    for mod, pip_name, purpose in OPTIONAL:
        state = "已安装" if _installed(mod) else "未安装"
        log(f"      ℹ️ 可选依赖 {pip_name}（{purpose}）：{state}")

    if not missing:
        return True
    if not auto_install:
        log(f"      ❌ 请先安装：{sys.executable} -m pip install {' '.join(missing)}")
        return False

    log("      正在尝试自动安装缺失依赖（需要联网）...")
    req = os.path.join(BASE_DIR, "requirements.txt")
    args = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"] + missing
    if os.path.isfile(req):
        args = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-r", req]
    try:
        res = subprocess.run(args, capture_output=True, text=True, timeout=600)
        if res.returncode == 0:
            log("      ✅ 依赖安装完成，请重新启动本程序")
        else:
            tail = ((res.stderr or "") + (res.stdout or "")).strip().splitlines()[-6:]
            log("      ❌ 自动安装失败，请用管理员命令行手动执行：")
            log(f"         {sys.executable} -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple")
            for line in tail:
                log("         " + line)
        return False
    except Exception as e:
        log(f"      ❌ 自动安装异常：{type(e).__name__}: {e}")
        return False


def check_files() -> bool:
    ok = True
    for name in ("server.py", os.path.join("static", "index.html"), os.path.join("static", "app.js")):
        p = os.path.join(BASE_DIR, name)
        if os.path.isfile(p):
            log(f"      ✅ {name}")
        else:
            log(f"      ❌ 缺少文件 {name}（压缩包可能没解压完整，请重新解压全部文件）")
            ok = False
    return ok


def check_writable() -> bool:
    try:
        probe = os.path.join(BASE_DIR, ".write_probe")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        log("      ✅ 当前目录可写（导出与缩略图缓存需要）")
        return True
    except OSError as e:
        log(f"      ⚠️ 当前目录不可写：{e}（建议把整个文件夹解压到 D 盘或桌面再运行）")
        return True


def main() -> int:
    check_only = "--check" in sys.argv
    log("=" * 62)
    log(" 中盛建筑（ZSA）智能资料归档工作台 · 环境自检与启动")
    log("=" * 62)
    log()

    ok_py = check_python()
    log()
    log("[2/4] 检查项目文件完整性")
    ok_files = check_files()
    log()
    log("[3/4] 检查第三方依赖")
    ok_deps = check_deps(auto_install=not check_only)
    log()
    log("[4/4] 检查目录读写权限")
    check_writable()
    log()

    if check_only:
        log("自检结束（--check 模式不启动服务）。报告已写入：启动日志.txt")
        flush_log()
        return 0 if (ok_py and ok_files and ok_deps) else 1

    if not (ok_py and ok_files):
        log("启动中止：请先解决上面的 ❌ 项。")
        flush_log()
        return 1
    if not ok_deps:
        log("启动中止：依赖未就绪，按上面提示安装后重试。")
        flush_log()
        return 1

    log("环境就绪，正在启动本地服务（关闭窗口即停止）...")
    flush_log()

    port = "8765"
    flags = []
    for a in sys.argv[1:]:
        if a.isdigit():
            port = a
        elif a.startswith("--"):
            flags.append(a)
    os.chdir(BASE_DIR)
    sys.path.insert(0, BASE_DIR)
    try:
        import server
        sys.argv = ["server.py", port] + flags
        server.main()
        return 0
    except SystemExit as e:
        return int(e.code or 0)
    except Exception:
        log("启动失败，详细错误如下：")
        for line in traceback.format_exc().splitlines():
            log("  " + line)
        flush_log()
        return 1


if __name__ == "__main__":
    sys.exit(main())
