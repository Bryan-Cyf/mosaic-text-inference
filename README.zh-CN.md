<p align="center">
  <a href="#效果预览">
    <img width="100" src="docs/assets/logo.png" alt="Mosaic Text Inference logo" />
  </a>
</p>

<h1 align="center">Mosaic Text Inference</h1>

<p align="center">
  <b>通过马赛克逆向分析与字形匹配，推断图片中被打码的中文</b>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-blue.svg" /></a>
  <a href="https://www.python.org/"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" /></a>
  <img alt="Platform Windows" src="https://img.shields.io/badge/Platform-Windows-lightgrey.svg" />
  <a href="#agent-skill"><img alt="AI Coding Agent" src="https://img.shields.io/badge/AI%20Coding-Agent-6f42c1.svg" /></a>
  <a href="https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml"><img alt="Tests" src="https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml/badge.svg" /></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <b>简体中文</b>
</p>

<p align="center">
  <a href="#效果预览">效果预览</a>
  ·
  <a href="#快速开始">快速开始</a>
  ·
  <a href="#agent-skill">Agent Skill</a>
  ·
  <a href="#日常使用">命令参考</a>
</p>

Mosaic Text Inference 是一个可在本机运行的 Agent Skill，适用于文档、表格、网页、应用界面和聊天记录等图片。它根据色块明暗和残留笔画，搜索最符合图像的文字组合。你可以让 Codex 按版面顺序给出候选和依据，也可以用 Python 命令行复核每个区域的匹配误差。

通用流程用 `scan` 检查马赛克网格，再用 `match` 按区域匹配。它不依赖图片来自哪个应用，但需要校准字体、字号、背景和网格。`auto` 额外提供了特定微信布局的自动定位。

> [!IMPORTANT]
> 仅用于自己的图片或经授权的脱敏检查。请勿尝试获取他人的私密信息。匹配结果不能作为原文的证明。

## 效果预览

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

核心原理其实是 **逆向模拟马赛克生成过程，通过像素误差寻找最可能的原文**。整个过程结合了图像处理、字体渲染、数学优化和语言推理。

以均值马赛克为例，一个 9 × 9 像素的方块用 81 个像素的平均颜色填充。笔画的位置仍会影响色块的明暗。比如在浅底深字的截图中，“一”和“十”都有横笔，但“十”多了一条竖笔，竖笔经过的色块也会变暗。程序利用这些差异缩小候选范围。

1. **网格检测与校准**　扫描像素颜色的跳变位置，估计色块大小和起点。结合文字区域宽度、可见字形和排版，确定字距与基线。
2. **字形渲染与面积加权**　通过 [Windows DirectWrite](skills/mosaic-text-inference/scripts/glyphs.py) 渲染候选字形，保留抗锯齿产生的灰阶。根据每个像素落入色块的面积计算加权平均值。默认搜索 3,755 个一级汉字及全角标点。
3. **整行联合搜索**　14 像素的字宽与 9 像素的网格无法逐字对齐，同一列色块可能同时含有两个字的笔画。[匹配器](skills/mosaic-text-inference/scripts/matching.py) 用动态规划合并相邻字的贡献，并用 KD 树加速最近邻搜索，找出整行平方误差最小的组合。
4. **像素复核与语言推理**　匹配器将可见的残留笔画纳入像素评分。当多个候选的误差接近时，Agent 结合上下文判断哪种读法更合理，再用同一网格复核整句。仍无法区分的字保留备选。

## 快速开始

完整匹配需要 **Windows、DirectWrite、微软雅黑和 Python 3.10+**。其他系统可用 `scan` 检查色块。安装依赖时请选用之后实际运行脚本的解释器。

在 PowerShell 中运行下面的命令即可复现日程表示例，无需 Agent 或模型密钥。

```powershell
git clone https://github.com/Bryan-Cyf/mosaic-text-inference.git
cd mosaic-text-inference
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$skill = "skills/mosaic-text-inference"
& $py -m pip install -r "$skill/requirements.txt"
& $py "$skill/scripts/mosaic.py" match examples/schedule.png --jobs examples/schedule.json
```

## Agent Skill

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

## 日常使用

下面的命令复用[快速开始](#快速开始)中的 `$py` 和 `$skill`。

**检查指定区域的色块间隔**

```powershell
& $py "$skill/scripts/mosaic.py" scan examples/schedule.png --box 122 59 221 77
```

**按表格字段匹配候选文字**

```powershell
& $py "$skill/scripts/mosaic.py" match examples/schedule.png --jobs examples/schedule.json
```

**自动定位深色聊天气泡**

```powershell
& $py "$skill/scripts/mosaic.py" auto examples/mosaic.png
```

**在相同网格上比较两种标点**

```powershell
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
