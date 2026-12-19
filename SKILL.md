---
name: pixel-music-video
description: Produces an original, code-rendered pixel-art music video ("Opus 5.5 pixel animation" look) for a song file - beat analysis, NetEase word-timed lyrics aligned to the actual recording via Demucs vocal separation, one storyboard shot per lyric line, burned-in pixel karaoke subtitles, a 1080p H.264 master, plus 3:4 and 4:3 covers in the same style. Use when the user asks to make an MV / 音乐视频 / 像素风MV / 像素动画 for a song or audio file, mentions "opus5.5风格", wants lyrics/subtitles synced to the music, reports lyrics and audio out of sync (歌词与配乐没对齐), or asks for an MV cover (封面).
---

# 像素风 MV 流水线

给一首歌做一支纯代码逐帧绘制的像素动画 MV：
- 320×180 调色板画布，24fps，Bayer 抖动，最近邻放大到 1080p。
- 角色和场景都是原创的。
- 画面逐句对应歌词，卡拉 OK 字幕烧录在画面里，并且与录音对齐到 0.05 秒以内。
- 另外出 3:4 和 4:3 两张封面。

脚本都在本 skill 的 `scripts/` 目录。新项目先用 `new_project.sh` 把脚本复制进工作目录，再在工作目录里修改和运行。

## 硬性要求（都来自用户的明确反馈，不能违背）

1. **不参考用户已有视频的风格。** 所谓 "opus5.5 风格" 指的是：代码逐帧渲染、原创角色、有限调色板、像素网格，而不是模仿某个现成 MV。
2. **画面必须逐句对应歌词。** 每句歌词有专门的镜头；后半句有独立意象时，在后半句起点再切一镜。歌词里点名的事物，要在唱到那个字时出现（用 `cue()`）。
3. **歌词必须烧录进成片。** 采用像素卡拉 OK 字幕，逐字从左往右点亮。
4. **歌词必须和实际配乐对齐。** 绝不能假设官方时间轴和用户的文件一致：上传的文件常有额外的前导静音或不同的母带版本，这次就差了 2.03 秒。必须在分离出的人声上实测，并用 `check_sync.py` 给出数字。
5. **版权。** 不要把整段歌词贴进聊天或硬编码进代码。歌词文本放在 `_lyrics/`，渲染时读取。分镜注释只写意译，回复里只引用两三个字的关键词。
6. **用用户的语言汇报**（这个用户用中文）。结论放第一句，每一步都内嵌渲染图。

## 目录约定

```
<歌曲目录>/<歌名>_MV/
├── <歌名>_像素MV.mp4         成片
├── <歌名>_封面_3x4.png / _4x3.png
└── 制作/                     工作目录：脚本、project.json、fonts/、_lyrics/、_work/
```

`project.json` 有这些字段：
- `audio`：音频路径，相对于工作目录。
- `title`、`artist`。
- `highlight`：字幕里用冰蓝色点亮的词，一般是歌名。
- `out`：成片路径。
- `credit`（可选）：片尾署名。

## 流程

复制这份清单，逐项打勾：

```
- [ ] 1 建项目      scripts/new_project.sh <音频> ，填 project.json
- [ ] 2 节拍分析    python3 analyze.py  → 看 audio_overview.png 认段落
- [ ] 3 抓歌词      python3 fetch_lyrics.py "歌名 歌手"
- [ ] 4 分离人声    scripts/setup_demucs.sh（一次性），再跑 separate.py
- [ ] 5 对齐        python3 align.py → 处理 FLAGS → check_sync.py 全曲 ≥ 0.95
- [ ] 6 分镜        逐句意象表 → scenes.py 写场景 → render.py 的 PLAN
- [ ] 7 审阅        render.py sheet / lyricsheet / grid，逐张看图修
- [ ] 8 成片        render.py final → ffprobe 核对 → 抽帧
- [ ] 9 封面        cover.py 3x4 / 4x3，重新设计构图，看局部放大
- [ ] 10 汇报
```

所有命令都在工作目录里运行。系统自带的 `python3` 有 numpy、PIL 和 imageio_ffmpeg，Demucs 单独装在 venv 里（见第 4 步）。

### 1 建项目
运行 `bash <skill>/scripts/new_project.sh "<音频>"`。它会复制脚本（已存在的文件不覆盖），写 `project.json`，并下载 Fusion Pixel 字体（OFL 授权）。如果本机已有字体，设 `FONT_SRC=<目录>` 直接复制，不再下载。下载需要网络权限。

### 2 节拍分析
`analyze.py` 先把音频转成 `_work/audio.wav`（44.1kHz、16bit），然后输出：
- `audio.json`：节拍、强拍、段落分界。
- `audio_env.npz`：每帧的响度、低频、高频包络。
- `audio_overview.png`。

用 Read 工具打开 overview，结合段落分界认出前奏、主歌、副歌、间奏、桥段和尾奏。注意：间奏镜头按 `bar(n)` 排，但要等第 5 步对齐完成后再定，因为副歌结束在哪一小节取决于对齐结果。

### 3 抓歌词
`fetch_lyrics.py` 会列出候选，并自动选时长最接近音频的那首（翻唱版可能时长相同，要看歌手名核对；选错了用 `--id` 重抓）。候选表里的 `Δ` 是"音频比官方版长多少"，这是前导静音偏移的第一个线索。网易云上没有逐字歌词（YRC）时，`lyrics.py` 会把每句 LRC 均匀铺开，对齐流程照常可用。

### 4 分离人声
首次运行 `bash <skill>/scripts/setup_demucs.sh`。它会在 `~/.cache/pixel-mv/` 建一个共享的 venv，并预先下载权重，需要网络权限。然后运行：
```
TORCH_HOME=~/.cache/pixel-mv/torch ~/.cache/pixel-mv/venv/bin/python separate.py
```
产出 `_lyrics/vocals.wav`。在 Apple Silicon 的 CPU 上，一首 3 分半的歌大约 1 分钟。可以放到后台跑，同时做第 6 步的构思。

### 5 对齐（最容易出错的一步）
1. 运行 `python3 align.py`，它会在干声上：
   - 拟合全局偏移，打印最优值、次峰和"唱词内外人声占比"；
   - 逐句拟合字头偏移，写入 `_lyrics/align.json`；
   - 打印 FLAGS。
2. FLAGS 有三类，逐条处理：
   - **placeholder timing**：上游给这句填的是等长占位时间。用 `python3 align_show.py out.png a-b` 在频谱上找到真实起点，填进 `align.json` 的 `start["i"]`。旋律重复的句子可以借用同旋律句的节奏，`lyrics.py` 会自动套用。
   - **almost no voice**：某个字落在没有人声的地方，例如上游把字标在了人声结束之后。在频谱上找到它真正的位置（看谐波起点和长音的横带），填 `fix["i:k"] = [起点, 时长]`。
   - **onset fit disagrees**：这句的拟合值和全局偏移差得太多，已退回用全局值。用 align_show 看一眼，确认没问题即可。
3. 再跑一次 `align.py`（手填的 start/fix 会保留），然后运行 `python3 check_sync.py`：
   - 全曲平均 voiced 应 ≥ 0.95。低于 0.85 的句子会被单独列出，要逐句在频谱上确认（气声多的主歌即使对齐正确，也可能只有 0.88 左右）；
   - "official timing" 一列可以作为对照，看出修正前差多少。
4. 对齐结果改变后，所有按歌词卡的切点会自动跟着走，但手写的绝对时间要重新检查：片头标题的淡出、间奏的 `bar(n)`、片尾卡的起点。

### 6 分镜与场景
- 先写一张逐句意象表：行号、意象（意译）、场景名、关键字 cue、构图。每句最少一个镜头。整体要有叙事线，比如相恋、冷却、冰封、回望，开头和结尾要呼应。
- 场景写在 `scenes.py`，签名是 `fn(img, s)`。写法、可用的绘图函数和角色函数见 [reference.md](reference.md)。
- `render.py` 的 PLAN 用 `L(i)`（句首）和 `Hh(i)`（后半句）作为切点，它们会自动吸附到附近的拍子上。间奏用 `bar(n)`，快切用 `('montage', ...)`。
- 同一个场景放到不同长度的镜头里时，动画节奏要按 `s.T` 缩放。否则在短镜头里，"第 12 拍才发生"的事件永远不会出现。

### 7 审阅
用 Read 工具逐张看，发现问题就改，不要只看一两张：
- `python3 render.py sheet`：每个镜头抽两帧。
- `python3 render.py lyricsheet`：每句两帧，带字幕，用来核对画面和歌词是否对应。
- `python3 render.py grid 12 44.4 ...`：关键时刻放大看，比如 cue 落点、字幕点亮进度、转场。

### 8 成片
- `python3 render.py final` 输出 1920×1080，参数是 x264 `-tune animation`、CRF 14、BT.709 色彩标记、AAC 320k。
- 用 ffmpeg 核对时长和音视频流，再从 mp4 里抽几帧确认（不要只看渲染中间产物）。
- 成片之后再跑一次 `check_sync.py`，留下数字供汇报使用。

### 9 封面
- 运行 `python3 cover.py 3x4` 和 `python3 cover.py 4x3`。3:4 的画布是 180×240，4:3 是 240×180，都用最近邻放大 8 倍，调色板和像素密度与 MV 一致。
- `cover.py` 里的构图函数是《冰河时代》的范例。新歌要换成这首歌最强的那一个意象，保留"标题 / 故事 / 焦点物与署名"三段式的阅读顺序。
- 横版要重新排布，不要把竖版压扁：可以挪地平线、放大焦点、用远景填充两侧。
- 输出局部放大图，检查人物、裂纹、高光这类细节有没有画成意外的形状。修改一个比例后，要确认另一个比例的输出没变。

### 10 汇报
第一句写结论和成片路径，接着内嵌关键帧和封面图。如果之前说错过什么（例如对齐），直接说明错在哪里、现在的数字是多少，不要绕。

## 资源
- 画面规范、场景 API、字幕和编码参数、踩坑表：[reference.md](reference.md)
- 《冰河时代》完整实例（分镜表、对齐过程、封面决策）：[examples.md](examples.md)
