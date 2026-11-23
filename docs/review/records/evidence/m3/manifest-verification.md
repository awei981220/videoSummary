# M3 制品清单真实下载核对证据（Gate C）

> 日期：2026-11-23 ｜ 执行：编码方 ｜ 对象：`src/videosummary/tools_manifest.toml` 全部条目
> 制品原始文件留存于 `.acceptance/m3/dl/`（未入库，体积约 218MB）

## 1. 下载与校验记录

| 条目 | 制品 | size（字节） | sha256 | 交叉核对 |
|---|---|---|---|---|
| windows-amd64.yt-dlp | yt-dlp 2026.10.26 `yt-dlp.exe` | 23,575,744 | `f5389d36…177a7d` | 与官方 release `SHA2-256SUMS` 公布值**一致**；与本机旧缓存 bin 中同版本文件哈希**一致** |
| windows-amd64.ffmpeg | gyan.dev `ffmpeg-9.0.2-essentials_build.zip` | 114,768,076 | `60f46726…2047ba` | size 与源站 HEAD `Content-Length` **一致** |
| windows-amd64.ffprobe | 同上 zip（同归档两成员） | 同上 | 同上 | 同上 |
| macos-amd64.yt-dlp | yt-dlp 2026.10.26 `yt-dlp_macos` | 37,466,304 | `0f922c15…e0aa` | 与官方 `SHA2-256SUMS` 公布值**一致** |
| macos-amd64.ffmpeg | evermeet `ffmpeg-9.1.zip` | 26,555,632 | `9962f7b3…598a` | size 与 evermeet info API 公布值**一致**（evermeet 不公布 sha256，此为实测值） |
| macos-amd64.ffprobe | evermeet `ffprobe-9.1.zip` | 26,451,133 | `fe81b028…3918` | 同上 |
| macos-arm64.* | yt-dlp 同 macos-amd64；ffmpeg/ffprobe 复用 evermeet x86_64 制品 | — | — | evermeet 官方声明无 arm64 原生构建，arm64 经 Rosetta 2 运行 |

## 2. 归档成员路径核对（archive_member）

- `ffmpeg-9.0.2-essentials_build.zip` 含 `ffmpeg-9.0.2-essentials_build/bin/ffmpeg.exe`、`.../ffprobe.exe`（与清单一致）
- `ffmpeg-9.1.zip` 根含 `ffmpeg`；`ffprobe-9.1.zip` 根含 `ffprobe`（与清单一致）

## 3. 真实制品过 fix_tools 全流程（2026-11-23）

以已下载的真实制品为下载源执行 `fix_tools(["ffmpeg","ffprobe","yt-dlp"], platform=windows-amd64)`：

- sha256/size 校验全部通过；zip 成员提取正确；`os.replace` 原子落盘；同 URL 归档只取一次
- 二次执行幂等：`fixed: []`（已就绪项跳过，无重复下载）
- 产出二进制可运行：`ffmpeg.exe -version` → `ffmpeg version 9.0.2-essentials_build-www.gyan.dev`；`ffprobe.exe -version` 同版本
- 无 `.tmp` 临时文件残留

## 4. 备注

- yt-dlp.exe（PyInstaller 单文件）在工作区 D: 盘目录下直接运行报 `Could not create temporary directory`，同一文件（sha256 逐字节一致）在 `%USERPROFILE%`（C:）下运行正常——系杀毒/位置策略，与制品及安装流程无关；`--fix` 的实际落盘目标为 `~/.cache/videosummary/bin`（C:）。
- Windows 端到端真实下载验收（清缓存 → `v2s doctor --fix` → `v2s run`）属 §6.3B 场景②，在 Gate A 执行。
