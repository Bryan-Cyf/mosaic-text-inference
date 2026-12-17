# Mosaic Text Inference

**通用马赛克文字识别与推断** · 通过马赛克逆向分析和字形匹配，推断图片中被方块马赛克遮挡的中文。

[English](README.en.md) · [下载 Skill](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) · [校准指南](skills/mosaic-text-inference/references/matching.md) · [贡献指南](CONTRIBUTING.md)

[![Tests](https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml/badge.svg)](https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml)
![Windows](https://img.shields.io/badge/Windows-DirectWrite-2764BC)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
[![MIT](https://img.shields.io/badge/License-MIT-22863A)](LICENSE)

Mosaic Text Inference 是一个可在本机运行的 Agent Skill，适用于文档、表格、网页、应用界面和聊天记录等图片。它根据色块明暗和残留笔画，搜索最符合图像的文字组合。你可以让 Codex 按版面顺序给出候选和依据，也可以用 Python 命令行复核每个区域的匹配误差。

通用流程用 `scan` 检查马赛克网格，再用 `match` 按区域匹配。它不依赖图片来自哪个应用，但需要校准字体、字号、背景和网格。`auto` 额外提供了特定微信布局的自动定位。

> [!IMPORTANT]
> 仅用于自己的图片或经授权的脱敏检查。请勿尝试获取他人的私密信息。匹配结果不能作为原文的证明。

## 识别效果

### 表格字段 · 按区域匹配

| 打码图片 | 原图对照 |
|:---:|:---:|
| ![主题、地点、时间被马赛克覆盖的活动日程表](examples/schedule.png) | ![打码前的日程表](examples/schedule-clear.png) |

把每个单元格作为独立的文字区域。[参数文件](examples/schedule.json)提供字位数、坐标和色阶，未提供答案或候选词。两张图片由[日程表示例脚本](examples/make_schedule.py)生成。

| 字段 | 识别候选 | 平均绝对误差（MAE） |
|---|---|---:|
| 主题 | 城市摄影分享会 | 0.242 |
| 地点 | 市图书馆报告厅 | 0.217 |
| 时间 | 周六下午两点半 | 0.312 |

每个字段取 R 通道的 22 个色块。换图时需重新测量网格和字位，不能直接套用示例坐标。

### 聊天记录 · 自动定位气泡

| 打码截图 | 原图对照 |
|:---:|:---:|
| ![三条消息的文字被方块马赛克覆盖](examples/mosaic.png) | ![打码前的对话，约定周末在公园东门见面](examples/clear.png) |

运行 `auto` 时只输入左图，不提供原句。右图用于核对结果。两张图均可用[演示脚本](examples/make_demo.py)在本地生成。

| 消息 | 识别候选 | 平均绝对误差（MAE） |
|---|---|---:|
| 1 | 周末去公园吗？ | 0.231 |
| 2 | 好呀、几点见？ | 0.226 |
| 3 | 上午十点东门见 | 0.285 |

三条消息的汉字都与原图一致。第二句原图用的是逗号，程序选了顿号。两种标点的误差只差 0.012 个色阶，复核时应保留两种读法。

本次演示使用 Windows 微软雅黑，字宽 14 像素。每条测量 22 个色块，灰色气泡取 R 通道，绿色取 G 通道。误差按 0–255 色阶计算，不能换算成识别准确率。

## 技术原理

**把候选文字按相同方式打上马赛克，再看哪句话生成的色块最接近输入图。** 这就是项目采用的逆向推断方法。

以均值马赛克为例，一个 9 × 9 像素的方块用 81 个像素的平均颜色填充。笔画的位置仍会影响色块的明暗。比如在浅底深字的截图中，“一”和“十”都有横笔，但“十”多了一条竖笔，竖笔经过的色块也会变暗。程序利用这些差异缩小候选范围。

1. **网格检测与校准**　扫描像素颜色的跳变位置，估计色块大小和起点。结合文字区域宽度、可见字形和排版，确定字距与基线。
2. **字形渲染与面积加权**　通过 [Windows DirectWrite](skills/mosaic-text-inference/scripts/glyphs.py) 渲染候选字形，保留抗锯齿产生的灰阶。根据每个像素落入色块的面积计算加权平均值。默认搜索 3,755 个一级汉字及全角标点。
3. **整行联合搜索**　14 像素的字宽与 9 像素的网格无法逐字对齐，同一列色块可能同时含有两个字的笔画。[匹配器](skills/mosaic-text-inference/scripts/matching.py) 用动态规划合并相邻字的贡献，并用 KD 树加速最近邻搜索，找出整行平方误差最小的组合。
4. **候选复核**　如果遮挡边缘还露出笔画，程序可以逐像素比对，把残笔误差纳入评分。再替换容易混淆的字，检查整句误差变化，标出难以区分的位置。

## 快速开始

完整匹配需要 **Windows、DirectWrite、微软雅黑和 Python 3.10+**。其他系统可用 `scan` 检查色块。安装依赖时请选用之后实际运行脚本的解释器。

### 在 Agent 中使用

安装了 Node.js 后，可通过 [Skills CLI](https://github.com/vercel-labs/skills) 安装到 Codex。

```powershell
npx skills add Bryan-Cyf/mosaic-text-inference --skill mosaic-text-inference -a codex -g
```

也可从 [Releases](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) 下载 `mosaic-text-inference.zip`，将整个同名文件夹解压到个人技能目录，例如 `~/.agents/skills/mosaic-text-inference/SKILL.md`。如已安装旧版，请先备份，避免在多个目录重复安装。

**两种方式都需要安装 Python 依赖。** 进入安装好的 Skill 目录后运行以下命令。

```powershell
python -m pip install -r requirements.txt
```

新开会话，附上有权处理的原图，可以这样提问。

> 用 $mosaic-text-inference 推断这张图里被马赛克遮住的文字，保留原有的段落和字段，标出不确定的字，逐项列出误差和依据。

Agent 会先按原图结构给出推测全文，再给出编号、误差、依据三列表格。遇到同分字可保留 `〔甲／乙〕`，证据不足时显示 `□`。详见[输出约定](skills/mosaic-text-inference/references/output.md)。

### 在本地复现实验

无需 Agent 或模型密钥。以下命令适用于 PowerShell。

```powershell
git clone https://github.com/Bryan-Cyf/mosaic-text-inference.git
cd mosaic-text-inference
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$skill = "skills/mosaic-text-inference"
& $py -m pip install -r "$skill/requirements.txt"

# 通用流程：先检查首个单元格的色块间隔，再按三个字段分别匹配
& $py "$skill/scripts/mosaic.py" scan examples/schedule.png --box 122 59 221 77
& $py "$skill/scripts/mosaic.py" match examples/schedule.png --jobs examples/schedule.json

# 聊天示例：自动定位深色气泡，不提供候选句
& $py "$skill/scripts/mosaic.py" auto examples/mosaic.png

# 用固定网格复核两种标点。第二条结果的 ranked 包含各自误差
& $py "$skill/scripts/mosaic.py" match examples/mosaic.png --jobs examples/jobs.json
```

脚本向标准输出写 JSON，每张图一行。`auto` 和 `scan` 可以传入多张图。`match` 接受同一张图的多个任务。坐标从左上角开始，区间不含右、下边界。参见[表格参数](examples/schedule.json)和[气泡参数](examples/jobs.json)。

## 适用范围

| 输入 | 建议 |
|---|---|
| 文档、表格、网页或应用截图 | 用 `scan` 和 `match` 按行或字段处理。当前字形匹配以微软雅黑、等宽中文和全角标点为主 |
| 原尺寸深色微信单行气泡 | 先试 `auto`。预设针对气泡高 36 px、字宽 14 px、块宽约 9 px 的布局 |
| 浅色、局部遮挡、多行、残留笔画 | 用 `scan` 检查，再按行校准 `match`。需要已知字距、基线、背景色或可用边缘 |
| 缩放、JPEG 重压缩、混合字体和表情 | 可能完全无法匹配。只报告有证据的部分 |
| 纯色覆盖、色块比单字更宽 | 无法从纯色区域取得原文字形。当前逐字求解器不支持超宽色块 |

## 如何复核结果

先看 `best_fit` 中的整句候选，再用 `alternatives_delta_sse` 找出换字后误差几乎不变的位置。把不同读法放进同一组 `candidates`，查看 `ranked` 中各自的误差。若根据语境改选另一句，应报告改选后那一句的分数。

完整参数见[本地像素匹配](skills/mosaic-text-inference/references/matching.md)。脚本只读用户指定的文件，不发网络请求。**向在线 Agent 发送图片时，附件和工具输出仍可能由平台处理。** 对保密要求高的文件，请只运行本地 CLI。不要在 Issue 或 PR 中提交真实聊天记录。

## 参与项目

- [SKILL.md](skills/mosaic-text-inference/SKILL.md) 定义触发条件和识别流程。
- [AGENTS.md](AGENTS.md) 给维护仓库的编码代理说明目录、验证命令和隐私边界。
- [CONTRIBUTING.md](CONTRIBUTING.md) 说明如何生成合成样例、运行测试和构建安装包。
- [SECURITY.md](SECURITY.md) 说明如何私下报告安全问题。

本项目采用 [MIT 许可证](LICENSE)。不包含字体文件，与微信、腾讯、微软或 OpenAI 无隶属关系。
