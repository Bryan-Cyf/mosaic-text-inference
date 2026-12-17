# Mosaic Text Inference

[中文](README.md) · [Releases](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) · [Contributing](CONTRIBUTING.md)

A Windows Agent Skill and Python CLI for evaluating **how much information remains in pixelated Chinese text**. It renders candidate glyphs locally and compares their block averages with the input. The Skill instructions and result templates are in Chinese.

Use only your own images or material you have permission to audit. The local Python tools do not make network requests. An online agent may process your uploads and tool output. Use the standalone CLI for sensitive material. Never post private screenshots in issues.

## What a small error can hide

| Synthetic input | Ground truth |
|:---:|:---:|
| ![Pixelated synthetic messages](examples/mosaic.png) | ![Three fictional messages about meeting at the park](examples/clear.png) |

The second message contains a comma (`，`). In a Windows run, the enumeration comma (`、`) scored **0.226** versus **0.238** for the original. Both values are mean absolute errors over 22 green-channel samples on a 0–255 scale. The lower-error candidate got the punctuation wrong. The fixtures share the renderer and geometry of the preset. They demonstrate behavior, not real-world accuracy.

## Install

Full matching requires Windows, DirectWrite, Microsoft YaHei and Python 3.10+. Only grid inspection works without Windows. No fonts are shipped.

```powershell
npx skills add Bryan-Cyf/mosaic-text-inference --skill mosaic-text-inference -a codex -g
```

Alternatively extract the release ZIP into your agent's skills directory, keeping the outer `mosaic-text-inference` folder (e.g. `~/.agents/skills/mosaic-text-inference/SKILL.md`). In either case, run `python -m pip install -r requirements.txt` **inside the installed Skill directory** using the interpreter your agent will call. Here is a sample prompt for a new session with an authorized screenshot.

> Use $mosaic-text-inference to list candidate messages in reading order. Mark ambiguities and report per-message errors.

## Run locally without an agent

```powershell
git clone https://github.com/Bryan-Cyf/mosaic-text-inference.git
cd mosaic-text-inference
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$skill = "skills/mosaic-text-inference"
& $py -m pip install -r "$skill/requirements.txt"
& $py "$skill/scripts/mosaic.py" auto examples/mosaic.png
& $py "$skill/scripts/mosaic.py" scan examples/mosaic.png --box 64 29 163 47
& $py "$skill/scripts/mosaic.py" match examples/mosaic.png --jobs examples/jobs.json
```

The CLI prints one JSON record per input. `auto` targets a narrow dark WeChat layout with 36 px bubbles, 14 px glyphs and roughly 9 px blocks. For other layouts, use `scan` and configure `match` with measured coordinates. The [example jobs](examples/jobs.json) include an explicit punctuation comparison. See the [Chinese parameter guide](skills/mosaic-text-inference/references/matching.md).

The solver integrates pixel coverage over each tile. Dynamic programming accounts for a tile column shared by adjacent glyphs. The default search covers first-level GB2312 characters and punctuation. Font versions, rescaling, recompression and variable-width text can change the result or prevent matching entirely. Flat fills give no glyph evidence. Ties are marked with `□`. Never treat a candidate as proof of what someone said.

[MIT](LICENSE) · [Security](SECURITY.md) · [Repository guidance](AGENTS.md)
