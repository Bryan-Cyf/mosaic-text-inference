# Mosaic Text Inference

[中文](README.md) · [Releases](https://github.com/Bryan-Cyf/mosaic-text-inference/releases/latest) · [Contributing](CONTRIBUTING.md)

A Windows Agent Skill and Python CLI for **inferring Chinese text from pixelated chat screenshots**. It uses block colors and visible stroke fragments to rank possible readings locally. The Skill instructions and result templates are in Chinese.

Use only your own images or material you have permission to audit. The local Python tools do not make network requests. An online agent may process your uploads and tool output. Use the standalone CLI for sensitive material. Never post private screenshots in issues.

## Recognition example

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

**The solver works backward from the mosaic by simulating how each candidate would look after pixelation.** With block averaging, one 9 × 9 tile takes the mean color of 81 pixels. The characters `一` and `十` both have a horizontal stroke. On a light background, the extra vertical stroke in `十` darkens the tiles it crosses, helping the solver distinguish the two.

1. **Grid detection.** Scan color transitions to estimate block spacing and alignment. Use the layout and visible text to establish glyph width and baseline.
2. **Glyph rendering and area weighting.** [DirectWrite](skills/mosaic-text-inference/scripts/glyphs.py) renders 3,755 first-level GB2312 characters and punctuation by default. Each antialiased pixel contributes in proportion to its overlap with the tile.
3. **Line search.** A 9 px tile can straddle two 14 px glyphs. The [solver](skills/mosaic-text-inference/scripts/matching.py) uses dynamic programming to combine their contributions and a KD-tree to accelerate nearest-neighbor queries. It minimizes the total squared error across the line.
4. **Verification.** Where strokes remain visible, their pixel differences can also contribute to the score. Compare alternative readings under the same grid and flag close matches.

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

Font versions, rescaling, recompression and variable-width text can change the result or prevent matching entirely. Flat fills give no glyph evidence. Ties are marked with `□`. Never treat a candidate as proof of what someone said.

[MIT](LICENSE) · [Security](SECURITY.md) · [Repository guidance](AGENTS.md)
