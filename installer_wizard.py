# -*- coding: utf-8 -*-
"""ZSA Space 独立 Windows 安装向导（支持一键安装/自选目录/桌面与开始菜单快捷方式/控制面板卸载注册/--silent静默测试）"""
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import winreg

APP_NAME = "ZSA Space"
APP_VER = "2.0.0"
PUBLISHER = "ZSA 中盛建筑 · Vchoice 维创品牌 · 海芯新场景"
BUNDLE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
PAYLOAD_EXE = os.path.join(BUNDLE_DIR, "payload", "ZSA Space.exe")
ICON_PATH = os.path.join(BUNDLE_DIR, "assets", "zsa_space.ico")
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def default_install_dir() -> str:
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME)


def _create_shortcut(lnk: str, target: str, workdir: str, args: str = "", desc: str = ""):
    os.makedirs(os.path.dirname(lnk), exist_ok=True)
    esc = lambda s: s.replace("'", "''")
    ps = (
        f"$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('{esc(lnk)}');"
        f"$s.TargetPath = '{esc(target)}'; $s.WorkingDirectory = '{esc(workdir)}';"
        f"$s.Arguments = '{esc(args)}'; $s.IconLocation = '{esc(target)},0';"
        f"$s.Description = '{esc(desc)}'; $s.Save()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, creationflags=NO_WIN)


def _register_uninstall(install_dir: str, exe_path: str):
    uninst_bat = os.path.join(install_dir, "卸载_ZSA_Space.bat")
    desk = os.path.join(os.path.expanduser("~"), "Desktop")
    start_dir = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", APP_NAME)
    with open(uninst_bat, "w", encoding="gbk", errors="ignore") as f:
        f.write(
            "@echo off\r\n"
            'taskkill /F /IM "ZSA Space.exe" >nul 2>&1\r\n'
            f'del /F /Q "{os.path.join(desk, "ZSA Space.lnk")}" >nul 2>&1\r\n'
            f'del /F /Q "{os.path.join(desk, "ZSA 极速投递盒.lnk")}" >nul 2>&1\r\n'
            f'rmdir /S /Q "{start_dir}" >nul 2>&1\r\n'
            'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\ZSASpace" /f >nul 2>&1\r\n'
            f'del /F /Q "{exe_path}" >nul 2>&1\r\n'
            "echo ZSA Space 已卸载（个人知识库数据已保留）。\r\n"
        )
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\ZSASpace"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, f"{APP_NAME} · 智能知识空间工作台")
        winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VER)
        winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, install_dir)
        winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, f"{exe_path},0")
        winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, f'cmd /c "{uninst_bat}"')
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)


def perform_install(install_dir: str, make_desktop: bool, make_start: bool, on_step=None) -> str:
    src = PAYLOAD_EXE if os.path.isfile(PAYLOAD_EXE) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist", "ZSA Space.exe")
    if not os.path.isfile(src):
        raise FileNotFoundError(f"找不到内嵌程序包：{src}")

    if on_step:
        on_step(15, "正在准备安装目录…")
    subprocess.run(["taskkill", "/F", "/IM", "ZSA Space.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WIN)
    os.makedirs(install_dir, exist_ok=True)
    dst_exe = os.path.join(install_dir, "ZSA Space.exe")

    if on_step:
        on_step(45, "正在写入 ZSA Space 主程序…")
    if os.path.exists(dst_exe):
        os.remove(dst_exe)
    with open(src, "rb") as fin, open(dst_exe, "wb") as fout:
        shutil.copyfileobj(fin, fout, 1024 * 1024)

    if on_step:
        on_step(72, "正在创建桌面与开始菜单快捷方式…")
    if make_desktop:
        desk = os.path.join(os.path.expanduser("~"), "Desktop")
        _create_shortcut(os.path.join(desk, "ZSA Space.lnk"), dst_exe, install_dir, "", "ZSA Space 智能知识空间工作台")
        _create_shortcut(os.path.join(desk, "ZSA 极速投递盒.lnk"), dst_exe, install_dir, "--widget", "ZSA 极速投递盒 · 拖入文件自动打标入库")
    if make_start:
        sm = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", APP_NAME)
        _create_shortcut(os.path.join(sm, "ZSA Space.lnk"), dst_exe, install_dir, "", "ZSA Space 智能知识空间工作台")
        _create_shortcut(os.path.join(sm, "ZSA 极速投递盒.lnk"), dst_exe, install_dir, "--widget", "ZSA 极速投递盒")

    if on_step:
        on_step(90, "正在注册 Windows 应用与卸载信息…")
    _register_uninstall(install_dir, dst_exe)
    if on_step:
        on_step(100, "安装完成！随时双击桌面 ZSA Space 即可启动")
    return dst_exe


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(f"{APP_NAME} 安装向导")
    root.geometry("540x390")
    root.resizable(False, False)
    root.configure(bg="#0b101c")
    if os.path.isfile(ICON_PATH):
        try:
            root.iconbitmap(ICON_PATH)
        except Exception:
            pass
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass

    dir_var = tk.StringVar(value=default_install_dir())
    desk_var = tk.BooleanVar(value=True)
    start_var = tk.BooleanVar(value=True)
    launch_var = tk.BooleanVar(value=True)
    status_var = tk.StringVar(value="无需管理员权限 · 安装后自动生成桌面「ZSA Space」与「极速投递盒」")
    installed_exe = [None]

    tk.Label(root, text="ZSA Space", font=("Segoe UI Semibold", 22), fg="#f8fafc", bg="#0b101c").pack(anchor="w", padx=30, pady=(26, 2))
    tk.Label(root, text=f"{PUBLISHER}  ·  v{APP_VER}", font=("Microsoft YaHei UI", 9), fg="#94a3b8", bg="#0b101c").pack(anchor="w", padx=30, pady=(0, 18))

    tk.Label(root, text="安装路径", font=("Microsoft YaHei UI", 9), fg="#cbd5e1", bg="#0b101c").pack(anchor="w", padx=30)
    row = tk.Frame(root, bg="#0b101c")
    row.pack(fill="x", padx=30, pady=(4, 14))
    tk.Entry(row, textvariable=dir_var, font=("Consolas", 10), bg="#151d30", fg="#f1f5f9", insertbackground="#64d2ff", relief="flat", bd=6).pack(side="left", fill="x", expand=True)
    tk.Button(row, text="浏览…", font=("Microsoft YaHei UI", 9), bg="#1e293b", fg="#e2e8f0", relief="flat", padx=12, pady=5,
              command=lambda: dir_var.set(filedialog.askdirectory(initialdir=dir_var.get()) or dir_var.get())).pack(side="left", padx=(8, 0))

    cb_cfg = dict(bg="#0b101c", fg="#cbd5e1", selectcolor="#151d30", activebackground="#0b101c", activeforeground="#f8fafc", font=("Microsoft YaHei UI", 9))
    tk.Checkbutton(root, text="创建桌面快捷方式（ZSA Space + 极速投递盒）", variable=desk_var, **cb_cfg).pack(anchor="w", padx=30, pady=2)
    tk.Checkbutton(root, text="添加到开始菜单程序组", variable=start_var, **cb_cfg).pack(anchor="w", padx=30, pady=2)
    tk.Checkbutton(root, text="安装完成后立即启动 ZSA Space", variable=launch_var, **cb_cfg).pack(anchor="w", padx=30, pady=2)

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("ZSA.Horizontal.TProgressbar", troughcolor="#151d30", background="#38bdf8", bordercolor="#151d30", lightcolor="#38bdf8", darkcolor="#38bdf8")
    pbar = ttk.Progressbar(root, style="ZSA.Horizontal.TProgressbar", length=480, mode="determinate", maximum=100)
    pbar.pack(padx=30, pady=(18, 6), fill="x")
    tk.Label(root, textvariable=status_var, font=("Microsoft YaHei UI", 9), fg="#7dd3fc", bg="#0b101c").pack(anchor="w", padx=30)

    foot = tk.Frame(root, bg="#0b101c")
    foot.pack(fill="x", padx=30, pady=(18, 20))
    btn = tk.Button(foot, text="一键安装 ZSA Space", font=("Microsoft YaHei UI Semibold", 10), bg="#2563eb", fg="#ffffff", activebackground="#1d4ed8", relief="flat", padx=22, pady=8)
    btn.pack(side="right")

    def on_install():
        if installed_exe[0]:
            if launch_var.get():
                subprocess.Popen([installed_exe[0]], cwd=os.path.dirname(installed_exe[0]))
            root.destroy()
            return
        btn.config(state="disabled", text="正在安装…")

        def worker():
            try:
                exe = perform_install(
                    dir_var.get().strip() or default_install_dir(), desk_var.get(), start_var.get(),
                    on_step=lambda p, m: root.after(0, lambda: (pbar.config(value=p), status_var.set(m))),
                )
                installed_exe[0] = exe
                root.after(0, lambda: btn.config(state="normal", text="完成并启动" if launch_var.get() else "完成", bg="#10b981"))
            except Exception as exc:
                root.after(0, lambda: (btn.config(state="normal", text="重试安装"), messagebox.showerror("安装失败", str(exc))))

        threading.Thread(target=worker, daemon=True).start()

    btn.config(command=on_install)
    root.mainloop()


if __name__ == "__main__":
    if "--silent" in sys.argv:
        tdir = default_install_dir()
        if "--dir" in sys.argv:
            idx = sys.argv.index("--dir")
            if idx + 1 < len(sys.argv):
                tdir = sys.argv[idx + 1]
        no_sc = "--no-shortcuts" in sys.argv
        exe_out = perform_install(tdir, not no_sc, not no_sc)
        print(f"INSTALL_OK:{exe_out}")
    else:
        run_gui()
