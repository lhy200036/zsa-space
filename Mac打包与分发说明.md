# ZSA Space · macOS 安装包（.dmg）云端自动打包指南

本项目已完整适配 macOS（自动将数据库存至 `~/Library/Application Support/ZSA Space`、原生 Finder 定位 `open -R`、苹果 Retina `.icns` 图标与 `.dmg` 拖拽安装镜像），无需购买 Mac 即可用 GitHub 免费苹果编译机 3 分钟出包：

## 三步云端获取 `.dmg` 安装包
1. 在 GitHub 新建一个 **Private（私有）仓库**（例如 `zsa-space`）。
2. 在本项目目录打开 PowerShell，将代码推送上去：
   ```powershell
   git init
   git add .
   git commit -m "init ZSA Space cross-platform"
   git branch -M main
   git remote add origin https://github.com/<你的用户名>/<仓库名>.git
   git push -u origin main
   ```
3. 打开 GitHub 仓库顶部 **Actions** → 左侧选择 **Build ZSA Space macOS DMG** → 点击右侧 **Run workflow**。
   - 等待约 3 分钟运行绿灯后，点进该任务页面底部 **Artifacts**，直接下载 **`ZSA-Space-macOS-AppleSilicon-M1-M4`** 解压即得 **`ZSA_Space_macOS_AppleSilicon_M.dmg`**（若需 Intel 老款 Mac 版本亦可同步下载）。

## Mac 同事首次打开提示放行
发给同事双击 `.dmg`、将 `ZSA Space.app` 拖进 `Applications` 即可。因未使用苹果每年 $99 公证证书，首次打开如遇安全拦截，**右键点击 `ZSA Space.app` → 打开**，或在终端执行：
```bash
xattr -cr "/Applications/ZSA Space.app"
```
