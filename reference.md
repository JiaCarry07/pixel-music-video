# 参考：画面规范、场景 API、踩坑表

## 画面规范

| 项目 | 值 |
|---|---|
| 画布 | 320×180，每个像素存调色板索引（`np.uint8`），24fps |
| 放大 | ffmpeg `flags=neighbor` ×6 → 1920×1080，不允许任何平滑 |
| 人物镜头 | `ZOOM[scene] = (cx, cy)`：裁 160×90 再 ×2。整帧统一放大，同一帧里不混用两种像素密度 |
| 明暗与渐变 | 只用 Bayer 4×4 有序抖动（`apply` / `vgrad` / `glow` / `dither_fill`），不用 alpha 混合 |
| 调色板 | `engine.PAL_HEX` 共 48 个命名色。每首歌可以改色值，但要保留名字（`actors.py` 和字幕按名字取色） |
| 转场 | `cut`、`dissolve`（0.42 秒 Bayer 溶解）、`flash`（0.3 秒提亮，用在副歌起点、强拍、快切） |
| 文字 | Fusion Pixel 12px / 8px，`text()` / `fade_text()`，可以整数倍放大，带描边和阴影 |

调色板重映射表的用法：`apply(img, MAP, amount, mask)` 按抖动覆盖率把颜色换成另一套。
- 内置：`DARK`、`LIGHT`、`FROST`（结霜）、`WARM`（暖光）、`NIGHT`、`WHITE`、`GREY`。
- 自定义：`_map(lambda rgb: ...)`，例如 `WATER = _map(lambda c: c*[.3,.45,.7] + [12,34,74])`。

## 场景 API 速查

场景签名是 `fn(img, s) -> None | dict(zoom=(cx,cy), shake=(dx,dy))`。

**镜头时钟 `s`**：
- `t`：歌曲时间；`lt`：进入本镜头的时间；`T`：镜头时长；`k`：0 到 1 的进度。
- `b`：进入本镜头的拍数；`bi` / `ph`：拍序号和拍内相位；`p`：拍点脉冲（每拍为 1，随后衰减）。

**engine**：
- 基础图形：`canvas` `rect` `px` `pts` `mask_box` `disc` `ellipse` `ring` `line` `poly` `sprite`（ASCII 精灵图）`heart`。
- 抖动与色彩：`apply` `vgrad` `glow` `dither_fill` `shift`。
- 文字：`text` `text_mask`。
- 天气：`snow` `streak_snow` `stars`。
- 节拍：`BEATS` `SPB` `bar(n)` `beat_info` `pulse` `env(name, t)`（name 为 rms / low / high / onset / loud）。
- 缓动与随机：`ease` `ease_out` `ease_in` `lerp` `step` `rng`。

**actors**（角色以脚底中心为锚点，约 28px 高）：
- `person(img, x, y, who='she'|'he', facing=1|-1|0, t, walk=相位, arms=(近, 远)角度, sit, crouch, wind, outfit='winter'|'summer', remap, solid, frozen)`：返回头顶的 y。
- `portrait(img, cx, cy, who, t, mouth, eyes='open'|'sad'|..., look, tear)`：大头特写。
- 其他：`breath` `cabin` `pine` `round_tree` `mammoth` `campfire` `sparks` `bubble` `icon` `ice_block` `phone` `frost_grow` `crack_path` / `draw_path` `aurora` `footprints`。
- 换主角：修改 `LOOK`（配色）和 `HEADS`（头部 ASCII）。

**scenekit**：
- `S`、`layer()` / `paste(img, L, MAP, amount)`：透明层用 `T_` 标记，可以对一个图层做局部重映射，比如人物结霜。
- `fade_text`、`cue(t, '词', k, default)`。
- 景物：`hill` / `hill_y` `cloud` `mountains` `snow_ground` `night_sky` `flash` `water_surface` `ripple` `tiny_house`。

## 场景写法要点

- **动画跟镜头时间走**，用 `s.lt` 或 `s.b`；节奏型动作踩 `s.p` 或 `s.bi`。
- **复用的场景要按镜头长度缩放。** 例如 `b = s.b * max(1.0, 名义拍数 / (s.T / SPB))`，或者把事件时刻写成 `min(固定拍数, s.T/SPB * 比例)`。
- **歌词点名的事物落在字上**：`tq = cue(s.t, '击碎', 0, 默认时刻)`，然后用 `t - tq` 驱动破碎、消失、落下等动作。
- **字幕区要留空。** 字幕在 `y = H - 14` 附近，关键内容（人脸、手、焦点物）放在 y < 150 的范围。
- **人物不要太小。** 全景镜头里人物约 28px，情绪镜头用 ZOOM 或 `portrait`。
- **每个镜头只讲一件事。** 画面要能一眼读懂，宁可多切几镜，也不要在一镜里塞满。

## 分镜与切点规则

- `L(i)` / `Hh(i)`：在字头前 0.04 秒切；如果附近 −0.15 到 +0.05 秒范围内有拍点，就吸附到拍点。
- **前奏**：标题和歌手名必须在第一句人声前约 1.8 秒淡出完毕（`scenes.intro` 已按 `LINES[0].t0` 计算）。
- **间奏**：按 `bar(n)` 排，每 2 小节一镜。最后一句副歌的镜头要覆盖到这句唱完（`LINES[i].end`）。
- **桥段前**可以放一个心跳黑场（`LINES[i].end + 0.05` 切入），制造停顿。
- **回忆快切**：`('montage', t0, t1, [(scene, 起始偏移拍数), ...])`，flash 和 cut 交替。
- **片尾卡**：人声结束之后再进。淡出和署名的时间按 `s.lt` / `s.T` 计算，不要写死绝对秒数。

## 字幕规格（lyrics.py）

- **字形**：Fusion Pixel 12px，所有字共用同一个字身框（以 "国" 的行范围为准），字间距 1px，半句之间空 7px。
- **配色**：未唱为 `grey`，已唱为 `snow`，`highlight` 词已唱为 `blue`，擦除头为 `pale`。外加 1px `ink` 描边和右下阴影。
- **显示窗口**：每句在首字前 0.3 秒出现，唱完后保留 0.6 秒。下一句不会在上一句唱完之前把它顶掉。不连续的句子之间用 0.16 秒的抖动淡入淡出。

## 编码

```
-vf scale=1920:1080:flags=neighbor:out_color_matrix=bt709:out_range=tv,format=yuv420p
-c:v libx264 -preset slow -tune animation -crf 14 -x264-params colorprim=bt709:transfer=bt709:colormatrix=bt709
-colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 320k -shortest -movflags +faststart
```
音轨直接用原始文件，不用转码后的 `_work/audio.wav`。时间基准相同，但音质更好。

## 封面

| 比例 | 画布 | 输出 |
|---|---|---|
| 3:4 | 180×240 ×8 | 1440×1920 |
| 4:3 | 240×180 ×8 | 1920×1440 |

- 实现上，`cover.py` 通过 `PIX_SIZE` 环境变量改画布尺寸，然后复用 MV 的全部绘图函数。
- 标题：12px 字放大 3 倍（过长时自动降到 2 倍），ink 描边加 night 阴影，上半部分 snow、下半部分 pale，底部用抖动过渡到 blue2，笔画下沿随机挂冰凌（主题相关的装饰按歌换）。
- 版式三段：上是标题和天空，中是故事（人物、关系），下是焦点物和署名。4:3 版的处理：地平线上移、焦点物放大、远景（树、小屋）填充两侧。

## 踩坑表

| 现象 | 原因 | 处理 |
|---|---|---|
| 歌词整体早了约 2 秒 | 用户文件的前导静音比官方版多 | 在干声上拟合全局偏移（align.py），绝不默认偏移为 0 |
| 在混音上对齐，结果在 ±2 秒之间跳 | 伴奏每小节重复，相关峰会混叠 | 先用 Demucs 分离人声再对齐 |
| 某句逐字时间全部等长 | 上游的占位数据 | 在频谱上定起点，借用同旋律句的节奏（align.json 的 start） |
| 尾句的字标在人声结束之后 | 上游数据错误 | 看谐波和长音横带定位，写进 fix |
| 搜占位句起点时把偏移漏掉了 | 搜索区间没有加全局偏移 | 搜索区间要在"官方时间 + 偏移"附近 |
| "一" 显示成下划线 | 每个字形各自按包围盒裁剪，再底对齐 | 所有字共用同一个字身框 |
| 上一句还没唱完字幕就被换掉 | 显示窗口只按句首计算 | 用 `_windows()` 规则 |
| 复用的场景里，事件在短镜头中不发生 | 事件写死在第 N 拍 | 按 `s.T` 缩放 |
| 片头标题压在第一句人声上 | 淡出时间写死 | 按 `LINES[0].t0` 计算 |
| Demucs 报权重 hash 不匹配 | torch.hub 下载中断 | `setup_demucs.sh` 用 curl 断点续传预下载 |
| venv 里没有 PIL，系统 python 里没有 soundfile | 两套环境 | 只有 separate.py 在 venv 里跑；其余脚本用 wave + PIL |
| 成片颜色偏灰或偏色 | 缺少 BT.709 标记 | 使用上面的编码参数 |
| 封面上的裂缝像枯树、高光像刀砍 | 形状在小尺寸下被误读 | 局部放大检查，裂缝用 1px 锯齿加单侧高光，高光避开焦点物 |
| 封面横版显得挤 | 直接压扁了竖版 | 重新排布层高、焦点物尺寸和两侧填充 |
