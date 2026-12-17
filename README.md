# Mosaic Text Inference

**从规则马赛克中推断中文候选，并逐条给出可复算的匹配误差。**

[English](README.en.md) · [下载 Skill](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) · [校准指南](skills/mosaic-text-inference/references/matching.md) · [贡献指南](CONTRIBUTING.md)

[![Tests](https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml/badge.svg)](https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml)
![Windows](https://img.shields.io/badge/Windows-DirectWrite-2764BC)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
[![MIT](https://img.shields.io/badge/License-MIT-22863A)](LICENSE)

给聊天截图打上方块马赛克，还能看出多少文字？这个 Agent Skill 在本机渲染候选字形，模拟色块平均，再比较它们与原图的差异。可以让 Codex 帮你分析，也可以直接用 Python 命令行复核。

> [!IMPORTANT]
> 仅用于自己的图片或经授权的脱敏检查。请勿尝试获取他人的私密信息。低误差只能说明像素接近，无法证明对话原文。下列例子全部由代码生成。

## 先看一次误判

| 输入 · 马赛克 | 对照 · 虚构原文 |
|:---:|:---:|
| ![三条经过规则像素化处理的合成消息](examples/mosaic.png) | ![虚构对话，约定周末在公园东门见面](examples/clear.png) |

本机 Windows、微软雅黑、14 像素字宽。运行 `auto` 时只传入左图，字库中没有预先指定整句。

| 消息 | 最低误差候选 | 平均绝对误差 |
|---|---|---:|
| 1 | 周末去公园吗？ | 0.231 |
| 2 | 好呀、几点见？ | 0.226 |
| 3 | 上午十点东门见 | 0.285 |

第二句实际用了**逗号**。再次用同一网格比较，逗号的误差为 0.238，顿号为 0.226。两者只差 0.012 个色阶，读图时应保留两种可能。这也解释了为什么脚本不给“还原准确率”。

每条测量 22 个色块，灰色气泡用 R 通道，绿色用 G 通道，范围为 0–255。演示图按预设生成，便于复现实验，不能据此推算真实截图的成功率。系统字体版本可能影响结果。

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

## 如何判断结果

1. **渲染**　通过 Windows DirectWrite 生成本机字形。默认字库包含 3,755 个一级汉字和全角标点，可切换更大的字符集。
2. **计算**　按像素与色块的相交面积求加权平均。两个字可能共用一列色块，动态规划会合并相邻字的贡献，再求整行最低误差。
3. **复核**　看 `best_fit`、`ranked` 和 `alternatives_delta_sse`。若语境更支持另一种读法，请对最终句重新评分。候选分差与正确概率没有直接换算关系。

完整参数见[本地像素匹配](skills/mosaic-text-inference/references/matching.md)。脚本只读用户指定的文件，不发网络请求。**向在线 Agent 发送图片时，附件和工具输出仍可能由平台处理。** 对保密要求高的文件，请只运行本地 CLI。不要在 Issue 或 PR 中提交真实聊天记录。

## 参与项目

- [SKILL.md](skills/mosaic-text-inference/SKILL.md) 定义触发条件和识别流程。
- [AGENTS.md](AGENTS.md) 给维护仓库的编码代理说明目录、验证命令和隐私边界。
- [CONTRIBUTING.md](CONTRIBUTING.md) 说明如何生成合成样例、运行测试和构建安装包。
- [SECURITY.md](SECURITY.md) 说明如何私下报告安全问题。

本项目采用 [MIT 许可证](LICENSE)。不包含字体文件，与微信、腾讯、微软或 OpenAI 无隶属关系。
