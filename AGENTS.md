# ZSA 教育与建筑空间智能资料归档工作台（AGENTS.md）

## 1. 项目定位与业务背景
- **服务对象**：面向学校教育（特别是**国际学校、双语学校、IB/STEAM 教学空间**）与城市建筑空间设计企业（三大主体：`中盛建筑`、`维创文化`、`海芯科技`）。
- **核心能力**：
  - 本地非破坏性扫描近十年历史资料，自动过滤 3D/SU 碎贴图目录（`maps`/`textures`）；
  - 八维精准业务打标（正则词边界防误判 + 无业务词诚实归入待确认并附识别依据，严禁强套虚假部门）+ 多模态 AI 视觉看图打标（`vision_tagger.py`）；
  - 图片、PDF 首页、PPTX 封面真实缩略图渲染与画廊网格预览（`thumbnail_service.py`）；
  - 财务账目 L4 红线强制拦截（禁入公共网盘、禁外发 AI 接口）；
  - 局域网 NAS（SMB/Windows 共享）、WebDAV 与远程知识库 API 服务器认证直连网关（`lan_connector.py`）。
- **本地默认服务端口**：`http://127.0.0.1:8765`。
  启动链路（换机/复制后必须走这条，别直接开 `static/index.html`）：
  `一键启动_中盛资料分类打标工具.bat` → `launcher.py`（自检 Python/依赖/文件完整性）→ `server.py`。
  `launcher.py --check` 只做自检并写 `启动日志.txt`；`环境自检.bat` 是其双击入口。
  端口被占用时 `server.bind_server()` 会自动顺延，窗口里打印的真实地址才作数。

## 1.1 前后端接口契约（改动必须双向同步）
- 前端 `static/app.js` 实际调用的接口：`/api/state`、`/api/thumb`、`/api/preview`、`/api/pick-folder`、
  `/api/scan`、`/api/generate-demo`、`/api/update-record`、`/api/export-excel`、`/api/archive`、
  `/api/ai-enhance`、`/api/lan/test`、`/api/lan/connect`。
- `/api/state` 必须返回 `lan_config`；局域网连接返回体必须含 `ok/config/message`，成功还要带
  `folder/summary/records`，否则前端抽屉与状态灯会哑掉。
- `/api/preview`（灯箱）与 `/api/thumb`（卡片）都要对 L4 财务文件返回 404，且 id 非法时返回 400 而不是抛异常。
- 回归脚本：`verify_e2e.py`（含缩略图/预览/局域网探测断言），改动后必须跑通。

## 1.2 大图 / 内存红线（改缩略图相关代码前必读）
- `thumbnail_service` 里 `Image.MAX_IMAGE_PIXELS = 1_000_000_000` 且静默 `DecompressionBombWarning`：
  档案里常有 A0 扫描图与航拍全景（1~3 亿像素），默认 8900 万像素阈值会刷屏告警、1.78 亿直接抛错。
- JPEG 一律先 `im.draft(None, (max_side*2, max_side*2))` 预降采样再转码；解码走 `_THUMB_LOCK` 串行，
  避免多线程同时解大图把内存打爆；单图源文件 > 300MB 直接跳过封面（不影响入库与打标）。
- `/api/preview` 对 > 40MB 的原图退回缩略图，防止浏览器被几十 MB 扫描件拖停。
- 实测基线：12000×11000（1.32 亿像素）JPEG 出 520px 缩略图 ~0.05s、无告警；`verify_e2e.py` 必须仍全绿。

## 1.3 禁止「静默失败」（用户已踩过一次坑）
- 前端所有请求必须经 `apiPost()`；它已统一处理两类失败：`fetch` 抛错（后台被关）与响应非 JSON，
  都会 `setOffline(true)` 并 `throw` 带中文原因的 `Error`。
- 每个 `async` 按钮处理器必须有 `try/catch`，失败时 `notify(msg, 9000, "error")`（红条），
  **禁止**出现「点了没反应 / 卡在正在解析」。
- 长耗时操作要有即时反馈：`setScanBusy(true, "扫描中…")` 禁用按钮并改文案，`finally` 里复位。
- `/api/ping` 供前端探测在线状态；断线时顶部 `#offlineBar` 常驻，并每 15 秒自动重试。
- 目录不存在时后端用 `describe_missing_path()` 回复：说明盘符是否可用 + 最近存在的上级目录，
  别只回一句「目录不存在」。

## 2. 防卡死（防流式超时 EOF）开发铁律
- 在修改或新增本项目代码时，**必须按小颗粒度步骤拆分任务**；
- 单次 `write_file` / `edit_file` 控制在 **120 行以内**，优先使用模块化文件拆分或分段修改，避免单次超长输出引发流式网络中断；
- UI 视觉基调已全面升级为 **「Apple 液态玻璃（Liquid Glass）· 非线性弹簧动效 · 极简端点与光丝 3D 庞大脑图」**（支持深空暗玻与浅色银霜液态玻璃一键切换）：
  - 样式模块化拆分在 `static/css/`（`tokens.css` / `chrome.css` / `stage.css` / `gallery.css` / `overlays.css`），由 `static/style.css` 统一引入；
  - 材质要素：多层半透明液态玻璃（`backdrop-filter: blur(28px~42px) saturate(190%~210%)`）、顶部镜面高光描边、光随指针折射、全圆角胶囊悬浮顶栏/底坞、脱离屏幕边缘的 visionOS 悬浮玻璃抽屉、流动极光背景光晕；
  - 非线性动效：`static/mindmap_spring.js` 驱动阻尼弹簧物理（节点跨维度切换平滑变形、悬停弹性绽放、相机弹性归位与视差、顶栏/底坞滑动液态胶囊指示器）；
  - 3D 脑图：无矩形卡片堆砌，由 `mindmap_layout.js` + `mindmap_render.js` + `mindmap_engine.js` 构建「核心→一级分类→子项目→单文件端点 + 跨分支神经联结 + 156 端点广域神经星网」，带沿线游走突触光脉冲与 2D 标签防重叠避让。
