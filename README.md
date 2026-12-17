<p align="center">
  <a href="#preview">
    <img width="100" src="docs/assets/logo.png" alt="Mosaic Text Inference logo" />
  </a>
</p>

<h1 align="center">Mosaic Text Inference</h1>

<p align="center">
  <b>Infer pixelated Chinese text in images with local glyph matching</b>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-blue.svg" /></a>
  <a href="https://www.python.org/"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" /></a>
  <img alt="Platform Windows" src="https://img.shields.io/badge/Platform-Windows-lightgrey.svg" />
  <a href="#agent-skill"><img alt="AI Coding Agent" src="https://img.shields.io/badge/AI%20Coding-Agent-6f42c1.svg" /></a>
  <a href="https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml"><img alt="Tests" src="https://github.com/Bryan-Cyf/mosaic-text-inference/actions/workflows/test.yml/badge.svg" /></a>
</p>

<p align="center">
  <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="#preview">Preview</a>
  ·
  <a href="#quick-start">Quick Start</a>
  ·
  <a href="#agent-skill">Agent Skill</a>
  ·
  <a href="#command-reference">Command Reference</a>
</p>

A general-purpose Agent Skill and Python CLI for **inferring pixelated Chinese text in images**. It uses block colors and visible stroke fragments to rank possible readings in documents, tables, web pages, app screens and chats. The Skill instructions and result templates are in Chinese.

Use `scan` and `match` for text regions from any application. Matching requires a compatible font, text layout, color calibration and block grid. The optional `auto` command supports one specific chat layout.

> [!IMPORTANT]
> Use only your own images or material you have permission to audit. The local Python tools do not make network requests. An online agent may process your uploads and tool output. Use the standalone CLI for sensitive material. Never post private screenshots in issues.

## Preview

### Tables with region-based matching

| Pixelated image | Original for comparison |
|:---:|:---:|
| ![An event schedule with three pixelated fields](examples/schedule.png) | ![The original event schedule](examples/schedule-clear.png) |

The [schedule jobs](examples/schedule.json) provide character counts, coordinates and color calibration for each cell. They contain no answers or candidate strings. Both images come from the [schedule generator](examples/make_schedule.py).

| Field | Candidate | Mean absolute error (MAE) |
|---|---|---:|
| Topic | 城市摄影分享会 | 0.242 |
| Venue | 市图书馆报告厅 | 0.217 |
| Time | 周六下午两点半 | 0.312 |

Each field uses 22 red-channel samples. Measure fresh coordinates and spacing for other images.

### Chat with automatic bubble detection

| Pixelated screenshot | Original for comparison |
|:---:|:---:|
| ![Three messages covered by pixel blocks](examples/mosaic.png) | ![The original conversation about meeting at the park](examples/clear.png) |

The `auto` command received only the image on the left, with no candidate sentences. Use the image on the right to check the result. The [demo script](examples/make_demo.py) generates both images locally.

| Message | Candidate | Mean absolute error (MAE) |
|---|---|---:|
| 1 | 周末去公园吗？ | 0.231 |
| 2 | 好呀、几点见？ | 0.226 |
| 3 | 上午十点东门见 | 0.285 |

All Chinese characters matched the original in this example. The second message used a comma (`，`), while the solver favored an enumeration comma (`、`). Their errors differed by only 0.012 intensity levels. Both readings deserve consideration.

This run used Microsoft YaHei on Windows with 14 px glyphs. Each message contributed 22 samples on a 0–255 scale, using the red channel for gray bubbles and green for green bubbles. MAE measures pixel differences and cannot be converted to recognition accuracy.

## How it works

The core idea is to **infer the most likely original text by modeling how pixelation produces a mosaic and minimizing pixel-level error**. The workflow combines image processing, font rendering, mathematical optimization and language reasoning.

With block averaging, one 9 × 9 tile takes the mean color of 81 pixels. The characters `一` and `十` both have a horizontal stroke. On a light background, the extra vertical stroke in `十` darkens the tiles it crosses, helping the solver distinguish the two.

1. **Grid detection.** Scan color transitions to estimate block spacing and alignment. Use the layout and visible text to establish glyph width and baseline.
2. **Glyph rendering and area weighting.** [DirectWrite](skills/mosaic-text-inference/scripts/glyphs.py) renders 3,755 first-level GB2312 characters and punctuation by default. Each antialiased pixel contributes in proportion to its overlap with the tile.
3. **Line search.** A 9 px tile can straddle two 14 px glyphs. The [solver](skills/mosaic-text-inference/scripts/matching.py) uses dynamic programming to combine their contributions and a KD-tree to accelerate nearest-neighbor queries. It minimizes the total squared error across the line.
4. **Pixel verification and language reasoning.** The solver can incorporate visible stroke fragments into its score. When candidates have similar errors, the agent uses context to assess the readings, then checks the full line against the same grid. Unresolved alternatives remain visible.

## Quick Start

Full matching requires Windows, DirectWrite, Microsoft YaHei and Python 3.10+. Only grid inspection works without Windows. No fonts are shipped.

Run the schedule example in PowerShell without an agent or a model API key.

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

With Node.js installed, use the [Skills CLI](https://github.com/vercel-labs/skills) to add the skill to Codex.

```powershell
npx skills add Bryan-Cyf/mosaic-text-inference --skill mosaic-text-inference -a codex -g
```

Alternatively, download the [release ZIP](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) and extract it into your agent's skills directory. Keep the outer folder so the entry point is at `~/.agents/skills/mosaic-text-inference/SKILL.md`.

For either installation method, run the following command **inside the installed skill directory** using the interpreter your agent will call.

```powershell
python -m pip install -r requirements.txt
```

Start a new session, attach an image you have permission to analyze and try this prompt.

> Use $mosaic-text-inference to infer the pixelated text in this image. Preserve the reading order and field labels. Mark ambiguities and report the error for each region.

## Command Reference

The commands below reuse `$py` and `$skill` from [Quick Start](#quick-start).

**Inspect block spacing in a region**

```powershell
& $py "$skill/scripts/mosaic.py" scan examples/schedule.png --box 122 59 221 77
```

**Match text in individual table cells**

```powershell
& $py "$skill/scripts/mosaic.py" match examples/schedule.png --jobs examples/schedule.json
```

**Detect dark chat bubbles automatically**

```powershell
& $py "$skill/scripts/mosaic.py" auto examples/mosaic.png
```

**Compare two punctuation marks on the same grid**

```powershell
& $py "$skill/scripts/mosaic.py" match examples/mosaic.png --jobs examples/jobs.json
```

The CLI prints one JSON record per input. See the [schedule jobs](examples/schedule.json) for three independently calibrated table cells. The [chat jobs](examples/jobs.json) include an explicit punctuation comparison.

## Supported inputs

The general workflow targets fixed-width Chinese characters and full-width punctuation rendered in Microsoft YaHei. Use `scan` and configure `match` with measured coordinates. Only `auto` targets a specific dark WeChat layout with 36 px bubbles, 14 px glyphs and roughly 9 px blocks. See the [Chinese parameter guide](skills/mosaic-text-inference/references/matching.md).

Font versions, rescaling, recompression and variable-width text can change the result or prevent matching entirely. Flat fills give no glyph evidence. Ties are marked with `□`. Never treat a candidate as proof of the original text.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for tests and packaging, [AGENTS.md](AGENTS.md) for repository conventions, and [SECURITY.md](SECURITY.md) for private reports.

Released under the [MIT License](LICENSE).
