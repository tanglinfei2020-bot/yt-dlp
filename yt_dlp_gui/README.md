# yt-dlp 图形界面（yt_dlp_gui）

参考 [Mister Download Manager](https://github.com/anefzaoui/misterdownloadmanager) 的页面布局与功能，为 yt-dlp 提供的桌面图形界面。基于 Python 标准库 **tkinter/ttk** 实现，**无需安装任何第三方 GUI 依赖**（仅要求运行环境已安装 `yt-dlp`）。

## 启动方式

```bash
# 方式一：模块方式启动
python -m yt_dlp_gui

# 方式二：Windows 双击启动脚本
run_gui.bat
```

要求 Python 3.11+。合并音视频流、音频转码等功能需要 FFmpeg，可在「设置」中指定其位置。

## 功能清单（对标 MDM）

| MDM 功能 | 本界面对应实现 |
| --- | --- |
| 工具栏 | 添加下载、继续、暂停、取消、重试、删除、打开文件夹、迷你模式、主题切换、设置 |
| 分类侧栏 | 全部、下载中、排队中、已暂停、已完成、失败、已取消，点击即过滤列表 |
| 下载列表 | 名称、状态、进度、大小、实时速度、剩余时间、保存位置；支持点击表头排序、右键菜单、多选 |
| 添加下载 | 多行链接批量提交（支持播放列表）、7 种格式预设、字幕开关 |
| 队列与并发 | 后台线程执行，信号量控制最大并发任务数，超出自动排队 |
| 断点续传 | 暂停保留 `.part` 文件，继续时自动续传；失败任务可一键重试 |
| 迷你模式 | 置顶小窗展示活动下载的进度、速度与剩余时间 |
| 运行日志 | 底部日志面板实时呈现完整下载过程，按级别着色（DEBUG/INFO/WARNING/ERROR），含错误堆栈，支持一键清空 |
| 主题 | 浅色 / 深色一键切换，配置持久化 |
| 统计 | 侧栏展示各状态任务数量与已完成下载总字节 |
| 网络选项 | 代理、限速、浏览器 Cookie 导入、FFmpeg 路径；未显式配置代理时自动继承 Windows 系统代理 |
| 媒体选项 | 仅音频（MP3/M4A）、普通/自动字幕、缩略图嵌入 |

## 格式预设说明

| 预设 | 行为 |
| --- | --- |
| `best` | 最佳画质视频 + 最佳音频，自动合并 |
| `2160p` / `1080p` / `720p` / `480p` | 不超过对应分辨率的最佳组合 |
| `audio_mp3` | 仅下载音频并转码为 MP3 |
| `audio_m4a` | 仅下载音频并转码为 M4A |

## 配置文件位置

所有设置保存在 `~/.yt-dlp-gui/config.json`，删除该文件即可恢复默认设置。

## 模块结构

```text
yt_dlp_gui/
├── __main__.py          # python -m yt_dlp_gui 入口
├── app.py               # 主窗口、迷你模式与全部交互
├── dialogs.py           # 添加下载对话框、设置对话框
├── download_manager.py  # 后台下载引擎（线程 + YoutubeDL + 进度钩子）
├── log_bridge.py        # 日志桥接（logger 协议 → 线程安全队列）
├── settings.py          # 配置数据类与 JSON 持久化
└── theme.py             # 浅色/深色 ttk 主题
```

## 设计说明

- **线程模型**：每个任务在独立守护线程中运行 `YoutubeDL`，通过信号量限制并发；UI 线程每秒轮询刷新，工作线程不直接操作控件，保证 tkinter 线程安全。
- **状态机**：`queued → downloading → completed / failed / paused / cancelled`；暂停通过钩子抛出 `DownloadCancelled` 实现，恢复时利用 yt-dlp 的 `continuedl` 能力续传。
- **日志链路**：`YoutubeDL` 的 `logger` 参数接入 `log_bridge.GuiLogger`，与任务生命周期事件、异常堆栈一同进入队列，UI 轮询消费并按级别着色。
- **代理解析**：显式配置 → Windows 注册表系统代理 → 环境变量，逐级回退，解决注入环境变量干扰系统代理识别的问题。
- **FFmpeg 兜底**：启动时探测 FFmpeg（显式路径优先，其次 PATH）；缺失时视频任务自动回退为含音轨的单文件格式并在日志告警，避免产出无法播放的分离流。
- **数据契约**：任务状态集中在 `DownloadTask` 数据类，与 yt-dlp 的 info dict 解耦，便于后续扩展列与分类。
