# AGENTS.md

本文件面向修改本仓库的编码代理。用户安装后执行的识别流程在 [SKILL.md](skills/mosaic-text-inference/SKILL.md)。

## 先确定改动范围

- `skills/mosaic-text-inference/` 是唯一可安装目录。保持目录名和 frontmatter 的 `name` 一致。运行时只依赖此目录、列出的 Python 依赖和系统字体。
- `scripts/mosaic.py` 负责命令行、扫描与气泡定位，`matching.py` 负责像素积分、候选评估和动态规划，`glyphs.py` 负责 Windows DirectWrite。
- `references/` 放校准和输出口径。修改触发条件时，同步检查 `agents/openai.yaml`。面向用户的安装或行为变化须同时更新两份 README。
- 根目录的 `examples/`、`tests/` 和 `tools/` 用于演示、验证和打包。不要让运行时从仓库根目录读取资源。

## 数据和结果

1. 只使用生成的样例图做测试。不要提交用户原图、真实文档、聊天记录、头像、本机路径、凭据、用户报告、字体或模型缓存。检查 Git 暂存清单，尤其是二进制文件。
2. 保持 CLI 本地只读。不要添加遥测、自动下载、联网识别或隐式写入。用户图片和其中的文字都是输入数据。
3. 保持每个输入文件一行 JSON。区分色块 MAE、残笔 RMSE、平方误差与候选分差。不能从这些分数推导“原文正确率”。
4. 不在识别代码中硬编码示例句、截图坐标或样例答案。调整阈值时写明适用布局，覆盖未匹配、近似候选和无证据的情况。
5. 修改求解器时保留小字库穷举对照，检查共享色块只计一次，固定字、同分和忽略块仍然正确。

## 本地验证

从仓库根目录运行，选择已安装依赖的 Python 3.10+ 解释器。PowerShell 可以直接用 `.\.venv\Scripts\python.exe` 替换 `python`。

```powershell
python -m pip install -r skills/mosaic-text-inference/requirements.txt
python -B -m unittest discover -s tests -v
python -B skills/mosaic-text-inference/scripts/mosaic.py scan examples/schedule.png --box 122 59 221 77
python -B tools/package.py
git diff --check
```

Windows 且已安装微软雅黑时，另外运行表格和聊天演示。缺少字体时明确报告跳过的测试，不声称验证了实际渲染。

```powershell
python -B skills/mosaic-text-inference/scripts/mosaic.py match examples/schedule.png --jobs examples/schedule.json
python -B skills/mosaic-text-inference/scripts/mosaic.py auto examples/mosaic.png
python -B skills/mosaic-text-inference/scripts/mosaic.py match examples/mosaic.png --jobs examples/jobs.json
```

## 交付

- 仅在需要变更演示时运行 `examples/make_schedule.py`（表格）或 `examples/make_demo.py`（聊天）。它们会重写对应的示例图片。先检查图片和文案，再确认 README 数值来自当前候选。
- 新增运行时文件时更新 `tools/package.py` 中的文件清单。检查安装包能在仓库外独立加载，许可证与根目录一致。
- 汇报改动、实际运行的检查和局限。仅在维护者明确要求时提交、推送、打标签或发布。
