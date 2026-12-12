# yt-dlp 代码设计文档

## 1. 文档概述

### 1.1 分析对象

| 项目 | 内容 |
| --- | --- |
| 仓库地址 | https://github.com/tanglinfei2020-bot/yt-dlp |
| 上游项目 | [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp)（youtube-dl 的活跃分支） |
| 默认分支 | `master` |
| 项目定位 | 功能丰富的命令行音视频下载器（A feature-rich command-line audio/video downloader） |
| 主要语言 | Python（要求 **Python 3.11+**） |
| 许可证 | The Unlicense（公有领域贡献） |
| 本地源码路径 | `yt-dlp-master/` |

### 1.2 重要结论：该 Fork 与上游完全一致

经 GitHub Compare API 比对（`yt-dlp:master...tanglinfei2020-bot:master`），返回状态为 **`identical`，ahead_by=0、behind_by=0**，即该仓库**没有任何自定义提交或魔改内容**，是上游 yt-dlp 的纯镜像 Fork。因此本文档的分析结论等同于对当前上游 yt-dlp 主干代码的设计分析。

---

## 2. 功能概览

yt-dlp 以「**站点信息提取（Extract）→ 格式选择（Select）→ 文件下载（Download）→ 后处理（Post-process）**」为核心链路，主要功能如下：

1. **海量站点支持**：`yt_dlp/extractor/` 下包含 **900+ 个提取器文件、上千个站点**，通过 URL 正则匹配自动选择提取器；未命中时回退到 `GenericIE` 通用提取器。
2. **元数据提取**：标题、时长、上传者、章节、缩略图、字幕（含自动字幕）、评论、直播状态、播放列表等，统一组织为信息字典（info dict）。
3. **格式筛选与排序**：支持格式选择表达式（`-f`）、质量排序规则（`-S`）、过滤条件（`--match-filter`），可分离下载音视频流并自动合并。
4. **多协议下载**：内置 HTTP/HTTPS、HLS（m3u8）、DASH（mpd）、F4M、ISM、RTMP、WebSocket、Niconico/Soop/FC2/BunnyCDN 等专用下载器，并支持调用 aria2c、curl、ffmpeg 等外部下载器。
5. **后处理体系**：基于 FFmpeg 的转码/转封装/音轨抽取/字幕与缩略图转换，以及元数据改写、章节编辑、SponsorBlock 片段移除、缩略图嵌入、xattr 扩展属性写入等。
6. **网络能力**：代理（HTTP/SOCKS）、浏览器 Cookie 导入、TLS/浏览器指纹模拟（Impersonation，基于 curl-cffi）、限速、重试、请求自定义。
7. **插件机制**：支持以独立 Python 包或目录形式扩展提取器、后处理器、下载器与网络组件，无需修改主仓代码。
8. **自更新与多形态交付**：内置 `Updater` 自更新；提供 PyPI 包、PyInstaller 单文件可执行程序、平台无关 Shell 脚本等交付形态。
9. **嵌入式 API**：除 CLI 外，可直接在 Python 代码中实例化 `YoutubeDL` 类调用，并通过钩子（Hook）回调进度。

---

## 3. 总体架构

### 3.1 分层架构

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'fontSize':'18px', 'fontFamily':'Arial, sans-serif'}}}%%
flowchart TB
    subgraph CLI["**CLI 层（命令行入口）**"]
        A["__main__.py / yt_dlp.main()"]
        B["options.py<br/>参数解析与校验"]
        I["__init__.py<br/>_real_main 编排"]
    end

    subgraph CORE["**核心编排层**"]
        Y["YoutubeDL.py<br/>YoutubeDL 主类（门面+编排）"]
        P["plugins.py<br/>插件加载"]
        U["update.py / cache.py / cookies.py"]
    end

    subgraph EXTRACT["**提取层（900+ 站点）**"]
        EC["extractor/common.py<br/>InfoExtractor 基类"]
        ES["extractor/*.py<br/>各站点 IE 实现"]
    end

    subgraph DL["**下载层**"]
        DC["downloader/common.py<br/>FileDownloader 基类"]
        DS["http / hls / dash / f4m / ism<br/>rtmp / websocket / external 等"]
    end

    subgraph PP["**后处理层**"]
        PC["postprocessor/common.py<br/>PostProcessor 基类"]
        PS["ffmpeg / metadataparser / sponsorblock<br/>embedthumbnail / modify_chapters 等"]
    end

    subgraph NET["**网络与基础层**"]
        N["networking/<br/>RequestDirector + 多后端 Handler"]
        UT["utils / compat / aes / jsinterp / dependencies"]
    end

    CLI --> CORE
    CORE --> EXTRACT
    CORE --> DL
    CORE --> PP
    EXTRACT --> NET
    DL --> NET
    PP --> NET
    CORE --> UT
```

### 3.2 目录结构与模块职责

| 路径 | 职责 |
| --- | --- |
| `yt_dlp/__main__.py` | 模块入口，执行 `python -m yt_dlp` 时调用 `yt_dlp.main()` |
| `yt_dlp/__init__.py` | CLI 主流程：`parse_options`、`_real_main`、`main`、PP 装配、参数校验 |
| `yt_dlp/YoutubeDL.py` | **核心主类 `YoutubeDL`（约 4500 行）**，贯穿提取、处理、下载、后处理全链路的门面与编排器 |
| `yt_dlp/options.py` | 基于 optparse 的全部命令行选项定义与参数解析 |
| `yt_dlp/plugins.py` | 插件命名空间（`PluginFinder`/`PluginLoader`/`PluginSpec`）与加载逻辑 |
| `yt_dlp/extractor/` | 站点提取器；`common.py` 定义 `InfoExtractor` 基类，其余文件为各站点实现（类名以 `IE` 结尾） |
| `yt_dlp/downloader/` | 下载器；`common.py` 定义 `FileDownloader` 基类，按协议分文件实现 |
| `yt_dlp/postprocessor/` | 后处理器；`common.py` 定义 `PostProcessor` 基类，`ffmpeg.py` 为 FFmpeg 系列 |
| `yt_dlp/networking/` | 网络抽象：`RequestDirector` 统一调度，底层提供 urllib/requests/curl-cffi/websocket 等 Handler |
| `yt_dlp/utils/` | 工具库：`_utils.py`（通用函数）、`traversal.py`（字典遍历）、`_jsruntime.py`（JS 运行时封装）、`networking.py`、`progress.py` |
| `yt_dlp/compat/` | 跨版本/跨平台兼容层 |
| `yt_dlp/aes.py`、`jsinterp.py`、`socks.py`、`webvtt.py` | AES 加解密、JavaScript 解释器、SOCKS 协议、WebVTT 字幕处理 |
| `yt_dlp/cookies.py`、`cache.py`、`update.py` | 浏览器 Cookie 提取、磁盘缓存、自更新 |
| `yt_dlp/dependencies/` | 可选第三方依赖（如 Cryptodome）的延迟导入封装 |
| `test/` | 单元测试与提取器测试 |
| `devscripts/` | 维护者脚本（构建、发布、提取器脚手架等） |
| `bundle/` | PyInstaller 打包所需的运行时依赖（含 FFmpeg 等） |
| `pyproject.toml` | 构建配置；声明入口点 `yt-dlp = "yt_dlp:main"`、依赖与 Python 版本要求 |

### 3.3 核心数据模型：信息字典（info dict）

各阶段之间通过一个**普通 Python 字典**传递数据，这是全项目最核心的数据契约：

- **视频级字段**：`id`、`title`、`ext`、`url`、`protocol`、`duration`、`uploader`、`webpage_url`、`is_live`、`live_status`、`chapters`、`thumbnails`、`subtitles`、`automatic_captions`、`http_headers` 等。
- **格式字段**：`formats` 为格式字典列表，每项含 `format_id`、`vcodec`、`acodec`、`width/height`、`fps`、`tbr`、`filesize`、`url`、`ext` 等；格式选择后写入 `requested_formats`（多流）或 `requested_download`（单流）。
- **结果类型**：由 `_type` 标识，取值包括 `video`（默认）、`url`、`url_transparent`、`playlist`、`multi_video`、`compat_list`，决定 `process_ie_result` 的分发路径。
- **私有字段**：以下划线开头的字段（如 `_filename`、`__postprocessors`、`__files_to_move`）用于内部编排，可通过 `sanitize_info()` 在输出 JSON 前清理。

---

## 4. 主要流程

### 4.1 CLI 启动与主流程

`pyproject.toml` 中注册的控制台入口为 `yt-dlp = "yt_dlp:main"`，启动链路如下：

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'fontSize':'17px', 'fontFamily':'Arial, sans-serif'}}}%%
flowchart TD
    S(["**yt-dlp 命令启动**"]) --> M["main()<br/>设置 IN_CLI 标记与全局异常处理"]
    M --> RM["_real_main()"]
    RM --> PO["parse_options()<br/>options.py 解析参数、组装 ydl_opts"]
    PO --> L1{"列表类查询?<br/>--list-extractors 等"}
    L1 -- 是 --> L2["打印提取器/指纹目标信息后退出"]
    L1 -- 否 --> PL["加载插件 _load_all_plugins()"]
    PL --> CTX["with YoutubeDL(ydl_opts) as ydl<br/>初始化提取器/下载器/PP/缓存/Cookie"]
    CTX --> UPD{"--update / --rm-cache-dir?"}
    UPD -- 更新 --> UP["Updater.update()<br/>必要时重启新进程"]
    UPD -- 否 --> CHK{"存在 URL 或<br/>--load-info-json ?"}
    CHK -- 否 --> ERR["报错：必须提供至少一个 URL"]
    CHK -- info 文件 --> LI["ydl.download_with_info_file()"]
    CHK -- URL --> DL["ydl.download(all_urls)"]
    DL --> RC["返回退出码 _download_retcode"]
```

`main()` 同时承担全局异常到退出码的映射：`DownloadError`/`CookieLoadError` → 1，参数错误 → 2，`KeyboardInterrupt` → 中断提示，`BrokenPipeError` → 标准 SIGPIPE 处理。

### 4.2 下载全链路（核心时序）

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'fontSize':'16px', 'fontFamily':'Arial, sans-serif'}}}%%
sequenceDiagram
    participant U as **用户/CLI**
    participant Y as **YoutubeDL**
    participant IE as **InfoExtractor（站点 IE）**
    participant FD as **FileDownloader**
    participant PP as **PostProcessor**
    participant Net as **networking 层**

    U->>Y: download(url_list)
    loop 每个 URL
        Y->>Y: extract_info(url)
        Y->>Y: 遍历 _ies，ie.suitable(url) 匹配
        Y->>IE: extract(url)
        IE->>IE: initialize() → _real_extract(url)
        IE->>Net: 下载网页/接口、解析 JSON/JS
        Net-->>IE: 原始数据
        IE-->>Y: ie_result（info dict）
        Y->>Y: process_ie_result() 按 _type 分发
        Y->>Y: process_video_result()
        Note over Y: 字段清洗、字幕处理、DRM 过滤<br/>格式排序 sort_formats、build_format_selector 选流
        Y->>Y: process_info()
        Note over Y: 生成文件名、写 infojson/字幕/缩略图/描述
        Y->>FD: get_suitable_downloader() → dl()
        FD->>Net: 按协议拉取（含分片/断点续传）
        Net-->>FD: 媒体字节流
        FD-->>Y: 下载完成（success, real_download）
        Y->>PP: run_all_pps()（合并/转码/元数据等）
        PP-->>Y: 最终文件
        Y->>Y: record_download_archive() 记录归档
    end
```

关键方法职责：

| 方法（均位于 `YoutubeDL.py`） | 职责 |
| --- | --- |
| `download(url_list)` | 入口，逐 URL 调用 `extract_info`，并做输出模板冲突检查 |
| `extract_info()` | 选择合适的提取器（`suitable()` 匹配），处理下载归档与提前跳过 |
| `__extract_info()` | 调用 `ie.extract()`，补充默认字段，交给 `process_ie_result`；由 `_handle_extraction_exceptions` 装饰器统一处理重提取（`ReExtractInfo`）与地理限制等异常 |
| `process_ie_result()` | 按 `_type` 分发：`url` 递归提取、`url_transparent` 合并外层元数据、`playlist` 走播放列表流程、`video` 走视频流程 |
| `process_video_result()` | 字段合法性清洗、章节补全、字幕/缩略图处理、DRM 格式剔除、直播流处理、`FormatSorter` 排序与格式选择表达式求值 |
| `process_info()` | 单视频落地：匹配过滤、文件名生成、附属文件写入、选择下载器、执行下载、安排合并与修复（fixup）后处理器 |
| `dl()` | 实例化下载器并执行，回收成功标志与是否真实下载 |
| `run_all_pps()` / `run_pp()` | 按阶段（`pre_process`、`before_dl`、`post_process` 等）执行后处理器链 |

### 4.3 播放列表处理流程

播放列表条目的展开采用**惰性迭代**（`PlaylistEntries`/`PagedList`），避免一次性加载全部条目：

```mermaid
flowchart TD
    A["__process_playlist(ie_result)"] --> B["_playlist_level 加 1<br/>记录 URL 防止递归嵌套"]
    B --> C["迭代 entries（惰性/分页）"]
    C --> D{"__process_iterable_entry"}
    D --> E["_match_entry 匹配过滤<br/>日期范围/过滤器/最大下载数"]
    E --> F{"条目是否已解析?"}
    F -- "否（URL 引用）" --> G["递归 extract_info 解析"]
    F -- "是" --> H["process_ie_result 处理单视频"]
    G --> H
    H --> I{"还有条目?"}
    I -- 是 --> C
    I -- 否 --> J["层级减 1，清理播放列表状态"]
```

### 4.4 插件加载机制

`plugins.py` 通过自定义元路径查找器（`PluginFinder`）与加载器（`PluginLoader`），把插件目录映射为 `yt_dlp_plugins` 命名空间下的虚拟包：

1. 启动时由 `--plugin-dirs` 或默认路径（用户目录、可执行文件旁目录、`PYTHONPATH` 等）收集候选位置。
2. 各子包通过 `register_plugin_spec(PluginSpec(...))` 注册规则，例如提取器要求模块名 `extractor`、类名后缀 `IE`。
3. `load_all_plugins()` 按规则导入并校验类（带 `PLUGIN_NAME` 的类被视为插件），分别注入全局注册表（提取器、后处理器、下载器、网络组件）。
4. 插件类随后与内置实现一样参与 `suitable()` 匹配与调度，实现**对扩展开放、对修改关闭**。

---

## 5. 关键设计要点

1. **门面 + 模板方法**：`YoutubeDL` 是唯一门面；`InfoExtractor`、`FileDownloader`、`PostProcessor` 三个基类用模板方法固化骨架（如 `extract()` 调 `_real_extract()`、`initialize()` 调 `_real_initialize()`），子类只实现站点/协议差异。
2. **字典驱动的数据流**：全链路以 info dict 为唯一数据契约，弱耦合、易序列化（可 `--write-info-json` 落盘，再用 `--load-info-json` 恢复下载）。
3. **注册表 + 正则匹配**：提取器按注册顺序遍历，首个 `suitable()` 命中者处理 URL；`GenericIE` 兜底。
4. **统一网络抽象**：`RequestDirector` 按偏好选择 Handler，业务代码只面向 `Request`/`Response`，可无缝切换 urllib、requests、curl-cffi（浏览器指纹模拟）。
5. **钩子与可观测性**：提供进度钩子、后处理钩子、关闭钩子等回调接口；`minicurses` 与 `utils/progress.py` 负责终端进度渲染。
6. **健壮性设计**：分片下载与断点续传、多级重试与退避、`--abort-on-error`/`--ignore-errors` 策略、地理限制自动伪造 X-Forwarded-For 重试、下载归档（archive）防重复。
7. **可选依赖延迟导入**：`dependencies/` 与 `utils._jsruntime` 对 Cryptodome、curl-cffi、Node/Deno/Bun/QuickJS 等做能力探测式封装，缺失时降级而非启动失败。

---

## 6. 使用说明

### 6.1 安装

```bash
# 方式一：pip 安装（推荐，需 Python 3.11+）
pip install yt-dlp

# 方式二：升级到最新版
yt-dlp -U
# 或
pip install -U yt-dlp

# 方式三：下载官方单文件可执行程序（无需 Python 环境）
# https://github.com/yt-dlp/yt-dlp/releases 下载 yt-dlp.exe（Windows）/ yt-dlp（Linux/macOS）

# 方式四：源码直接运行
python -m yt_dlp --version
```

强烈建议同时安装 **FFmpeg** 并加入 `PATH`，用于合并分离的音视频流、转码与缩略图嵌入。

### 6.2 常用命令

```bash
# 1. 最简下载（自动选择最佳画质）
yt-dlp "https://www.youtube.com/watch?v=VIDEO_ID"

# 2. 查看所有可用格式（不下载）
yt-dlp -F "URL"

# 3. 指定格式下载（如 1080p MP4；bestvideo+bestaudio 自动合并）
yt-dlp -f "bestvideo[height<=1080]+bestaudio/best" "URL"

# 4. 仅提取音频为 MP3
yt-dlp -x --audio-format mp3 "URL"

# 5. 自定义输出文件名与目录（支持模板字段）
yt-dlp -o "~/Downloads/%(uploader)s/%(title)s.%(ext)s" "URL"

# 6. 下载字幕（含自动字幕）并嵌入
yt-dlp --write-subs --write-auto-subs --sub-langs "zh.*,en" --embed-subs "URL"

# 7. 下载播放列表，仅前 10 条
yt-dlp --playlist-items 1-10 "PLAYLIST_URL"

# 8. 从浏览器导入 Cookie（处理需登录/会员内容）
yt-dlp --cookies-from-browser chrome "URL"

# 9. 使用代理与浏览器指纹模拟
yt-dlp --proxy "socks5://127.0.0.1:1080" --impersonate chrome "URL"

# 10. 批量下载（URL 列表文件，每行一个；- 表示标准输入）
yt-dlp -a urls.txt

# 11. 模拟运行（只解析不下载，用于验证）
yt-dlp --simulate --print "%(title)s %(duration)s" "URL"

# 12. 限速、断点续传与重试
yt-dlp -r 2M --retries 10 --continue "URL"
```

完整选项以 `yt-dlp --help` 为准；支持站点见仓库内 `supportedsites.md`。

### 6.3 Python API 调用

```python
from yt_dlp import YoutubeDL

url = "https://www.youtube.com/watch?v=VIDEO_ID"

# 方式一：参数字典与 CLI 选项同名（下划线连接）
ydl_opts = {
    "format": "bestvideo[height<=1080]+bestaudio/best",
    "outtmpl": "%(title)s.%(ext)s",
    "merge_output_format": "mp4",
    "noplaylist": True,
}

with YoutubeDL(ydl_opts) as ydl:
    # download=True 直接下载；设为 False 则仅提取元数据
    info = ydl.extract_info(url, download=True)
    print(info["title"], info.get("duration"))
```

带进度钩子的示例：

```python
def progress_hook(status):
    if status["status"] == "downloading":
        print(f"已下载 {status.get('_percent_str', '?')} 速度 {status.get('_speed_str', '?')}")
    elif status["status"] == "finished":
        print("下载完成，开始后处理")

ydl_opts = {"progress_hooks": [progress_hook]}
with YoutubeDL(ydl_opts) as ydl:
    ydl.download(["URL"])
```

### 6.4 插件开发（扩展提取器示例）

在插件目录下建立如下结构（目录名固定为 `yt_dlp_plugins`）：

```text
yt_dlp_plugins/
└── extractor/
    └── my_site.py
```

```python
# my_site.py
from yt_dlp.extractor.common import InfoExtractor

class MySiteIE(InfoExtractor):
    IE_NAME = "mysite"
    _VALID_URL = r"https?://(?:www\.)?mysite\.com/video/(?P<id>\w+)"

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        title = self._og_search_title(webpage)
        video_url = self._search_regex(r'"videoUrl":"([^"]+)"', webpage, "video url")
        return {
            "id": video_id,
            "title": title,
            "url": video_url,
            "ext": "mp4",
        }
```

放置到默认插件目录或通过 `--plugin-dirs` 指定后，yt-dlp 即可自动识别该站点。后处理器、下载器、网络组件同理，分别放在 `postprocessor/`、`downloader/`、`networking/` 子目录并遵循对应基类与命名后缀。

### 6.5 从 info JSON 恢复下载

```bash
# 先落盘完整元数据
yt-dlp --write-info-json --skip-download "URL"
# 之后基于 info 文件直接下载（无需重新解析站点）
yt-dlp --load-info-json "VIDEO_ID.info.json"
```

---

## 7. 测试与构建

| 事项 | 命令 / 说明 |
| --- | --- |
| 运行测试 | `python -m pytest test/`（仓库基于自研测试基类 + pytest 组织） |
| 单文件构建 | 使用 PyInstaller，配合 `devscripts/` 下构建脚本与 `bundle/` 内运行时产物 |
| 代码规范 | `.pre-commit-config.yaml` 配置 pre-commit 钩子；`.editorconfig` 统一风格 |
| 依赖锁定 | `uv.lock` 提供可复现的依赖锁定环境 |
| 安全问题 | 见 `SECURITY.md`；代码中对 Cookie 作用域、快捷方式 URL 等均有专项安全处理 |

---

## 8. 总结

yt-dlp 是一个以 **`YoutubeDL` 门面类为编排中心、以 info dict 为数据契约、以「提取器—下载器—后处理器」三套基类为扩展骨架**的成熟 Python 工程。其设计亮点在于：注册表驱动的站点匹配、统一网络抽象与浏览器指纹模拟、惰性播放列表展开、完善的插件命名空间，以及围绕断点续传、重试、归档和错误策略构建的健壮性体系。

需要特别重申：**本次分析的 `tanglinfei2020-bot/yt-dlp` 仓库与上游 yt-dlp 主干完全一致（identical），不存在任何定制化魔改**；若后续计划在该 Fork 上做二次开发，建议基于当前主干建立独立特性分支，并优先通过插件机制而非直接修改内置代码进行扩展。
