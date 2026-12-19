# pixel-music-video

给一首歌做一支纯代码逐帧绘制的像素动画 MV，再配上同风格的封面。

- 320×180 调色板画布，24fps，Bayer 有序抖动，最近邻放大到 1920×1080。
- 角色和场景全部原创，由 Python + NumPy 逐像素绘制，不使用任何现成素材或生成式图像。
- 从网易云音乐取逐字歌词，用 Demucs 分离人声，把歌词对齐到你手上这份录音（上传文件常比官方版多出几秒前导静音）。
- 每句歌词配一个专门的镜头，歌词点名的事物在唱到那个字时出现。
- 像素卡拉 OK 字幕烧录进成片，逐字点亮。
- 输出 3:4 和 4:3 两张封面，调色板和像素密度与 MV 一致。

这套流程最初是一次和 AI 编程助手的对话里做出来的，之后整理成了一个 Agent Skill。仓库里的 `SKILL.md` 是给 AI 助手看的操作说明，`scripts/` 里是人也可以直接运行的脚本。

## 示例

下面两张封面来自第一个完整项目：G.E.M. 邓紫棋《冰河时代》。制作过程见 [examples.md](examples.md)。

| 3:4 | 4:3 |
|---|---|
| ![3:4 封面](docs/example_cover_3x4.png) | ![4:3 封面](docs/example_cover_4x3.png) |

## 环境

- macOS 或 Linux，Python 3.9 以上。
- `pip install numpy pillow imageio-ffmpeg`。imageio-ffmpeg 自带 ffmpeg，不用另外安装。
- 联网：下载 Fusion Pixel 字体（OFL 授权）、从网易云取歌词、首次安装 Demucs 及其模型权重。
- Demucs 装在独立的虚拟环境里，约占 500MB，由 `scripts/setup_demucs.sh` 一次性装好。

## 快速开始

```bash
# 1. 在歌曲旁边建工作目录（会下载字体）
bash scripts/new_project.sh "/path/to/song.wav"

# 2. 填好 <歌名>_MV/制作/project.json 里的 title、artist、highlight、out，然后：
cd "<歌名>_MV/制作"
python3 analyze.py                          # 节拍、段落、响度包络
python3 fetch_lyrics.py "歌名 歌手"          # 逐行和逐字歌词

# 3. 分离人声并对齐歌词
bash /path/to/pixel-music-video/scripts/setup_demucs.sh     # 只需一次
TORCH_HOME=~/.cache/pixel-mv/torch ~/.cache/pixel-mv/venv/bin/python separate.py
python3 align.py                            # 自动对齐，列出需要人工确认的句子
python3 align_show.py check.png 140-150     # 在人声频谱上核对被标出的句子
python3 check_sync.py                       # 逐句同步得分

# 4. 写分镜：改 scenes.py 和 render.py 里的 PLAN，然后审阅
python3 render.py sheet
python3 render.py lyricsheet
python3 render.py preview                   # 640x360 预览
python3 render.py final                     # 1920x1080 成片

# 5. 封面
python3 cover.py 3x4
python3 cover.py 4x3
```

完整流程、每一步的验收标准和踩坑记录：
- [SKILL.md](SKILL.md)：流程清单和硬性要求
- [reference.md](reference.md)：画面规范、绘图函数速查、切镜规则、编码参数、踩坑表
- [examples.md](examples.md)：《冰河时代》的分镜表、对齐过程和封面决策

## 作为 Agent Skill 使用

把整个仓库目录放进你的 AI 编程助手读取 skill 的位置（例如 `~/.cursor/skills/pixel-music-video/` 或 `~/.claude/skills/pixel-music-video/`），目录里要有 `SKILL.md`。之后让助手"给这首歌做个像素风 MV"，它会按 `SKILL.md` 的流程执行。

## 版权说明

- 本仓库只包含代码、文档和两张示例封面，不包含任何歌曲音频、歌词文本或 MV 成片。
- 歌词由脚本在运行时从网易云音乐获取，保存在工作目录的 `_lyrics/` 里，只用于你自己制作的视频。请确认你对所用音频和歌词有相应的使用权。
- 字体为 [Fusion Pixel Font](https://github.com/TakWolf/fusion-pixel-font)，采用 SIL Open Font License 1.1，由脚本在建项目时下载。
- 人声分离使用 [Demucs](https://github.com/facebookresearch/demucs)（MIT）。

## 许可

代码以 [MIT License](LICENSE) 发布。
