# Mosaic Text Inference

**通过马赛克逆向分析和字形匹配，推断聊天截图中被打码的中文。**

[English](README.en.md) · [下载 Skill](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) · [校准指南](skills/mosaic-text-inference/references/matching.md) · [贡献指南](CONTRIBUTING.md)

[![Tests](https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml/badge.svg)](https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml)
![Windows](https://img.shields.io/badge/Windows-DirectWrite-2764BC)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
[![MIT](https://img.shields.io/badge/License-MIT-22863A)](LICENSE)

Mosaic Text Inference 是一个可在本机运行的 Agent Skill。它根据色块的明暗变化和边缘残留的笔画，搜索最符合截图的文字组合。你可以让 Codex 按对话顺序列出候选和依据，也可以用 Python 命令行复核每条消息的匹配误差。

> [!IMPORTANT]
> 仅用于自己的图片或经授权的脱敏检查。请勿尝试获取他人的私密信息。匹配结果不能作为对话原文的证明。

## 识别效果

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

1. **网格检测与校准**　扫描像素颜色的跳变位置，估计色块大小和起点。结合气泡宽度、可见文字和排版，确定字距与基线。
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

> 用 $mosaic-text-inference 按对话顺序推断文字。标出不确定的字，并列出每条消息的误差和依据。

Agent 会先给出对话候选，再给出编号、误差、依据三列表格。遇到同分字可保留 `〔甲／乙〕`，证据不足时显示 `□`。详见[输出约定](skills/mosaic-text-inference/references/output.md)。

### 在本地复现实验

无需 Agent 或模型密钥。以下命令适用于 PowerShell。

```powershell
git clone https://github.com/Bryan-Cyf/mosaic-text-inference.git
cd mosaic-text-inference
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$skill = "skills/mosaic-text-inference"
& $py -m pip install -r "$skill/requirements.txt"

# 自动查找深色气泡，不提供候选句
& $py "$skill/scripts/mosaic.py" auto examples/mosaic.png

# 检查首条消息的色块间隔
& $py "$skill/scripts/mosaic.py" scan examples/mosaic.png --box 64 29 163 47

# 用固定网格复核两种标点。第二条结果的 ranked 包含各自误差
& $py "$skill/scripts/mosaic.py" match examples/mosaic.png --jobs examples/jobs.json
```

脚本向标准输出写 JSON，每张图一行。`auto` 和 `scan` 可以传入多张图。`match` 接受同一张图的多个任务。坐标从左上角开始，区间不含右、下边界。[示例参数](examples/jobs.json)仅对应演示图。

## 适用范围

| 输入 | 建议 |
|---|---|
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
