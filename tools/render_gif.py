#!/usr/bin/env python3
"""Render docs/demo.gif from the monitor's synthetic demo mode.

It runs the tool a few times (ok / quota / errors), parses the ANSI output and
paints each capture into an animated GIF. No real account data is involved:
agents-monitor --demo builds the data itself.

    python3 tools/render_gif.py [--out docs/demo.gif]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "agents-monitor"
DEFAULT_OUT = ROOT / "docs" / "demo.gif"
FONT_CANDIDATES = (
    Path.home() / ".local/share/fonts/fonts/JetBrains-Mono-Nerd-Font-Complete.ttf",
    Path("/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
)

BG = (11, 15, 20)
FG = (201, 209, 217)
FG_BOLD = (240, 246, 252)
FG_DIM = (110, 118, 129)
PALETTE = {
    31: (255, 107, 107),   # red
    32: (74, 222, 128),    # green
    33: (251, 191, 36),    # yellow
    34: (96, 165, 250),    # blue
    35: (192, 132, 252),   # magenta
    36: (34, 211, 238),    # cyan
    37: FG,
}

ANSI = re.compile(r"\x1b\[([0-9;]*)m")


def font_path() -> Path:
    for p in FONT_CANDIDATES:
        if p.exists():
            return p
    raise SystemExit("no monospace TTF font found; install JetBrains Mono or DejaVu Sans Mono")


def parse(line: str) -> list[tuple[str, tuple[int, int, int]]]:
    """Split one ANSI line into (text, colour) runs."""
    runs: list[tuple[str, tuple[int, int, int]]] = []
    bold = dim = False
    color = FG
    pos = 0
    for m in ANSI.finditer(line):
        if m.start() > pos:
            col = FG_DIM if dim else (FG_BOLD if bold else color)
            runs.append((line[pos:m.start()], col))
        params = [int(p) for p in m.group(1).split(";") if p] or [0]
        for p in params:
            if p == 0:
                bold = dim = False
                color = FG
            elif p == 1:
                bold = True
            elif p == 2:
                dim = True
            elif p == 22:
                bold = dim = False
            elif p in PALETTE:
                color = PALETTE[p]
        pos = m.end()
    if pos < len(line):
        col = FG_DIM if dim else (FG_BOLD if bold else color)
        runs.append((line[pos:], col))
    # the gauge track (░) reads as noise in a bitmap: draw it as a dim dot instead
    out: list[tuple[str, tuple[int, int, int]]] = []
    for text, col in runs:
        if "░" not in text:
            out.append((text, col))
            continue
        for part in re.split(r"(░+)", text):
            if not part:
                continue
            out.append(("·" * len(part), FG_DIM) if part.startswith("░") else (part, col))
    return out


def capture(scenario: str, errors: bool, columns: int) -> list[str]:
    cmd = [sys.executable, str(TOOL), "--demo", scenario, "--once", "--color", "--lang", "en"]
    if errors:
        cmd.append("--errors")
    env = dict(os.environ, COLUMNS=str(columns), LINES="60", AGENTS_MONITOR_DEMO=scenario)
    env.pop("AGENTS_MONITOR_OFFLINE", None)
    out = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
    if out.returncode not in (0, 1) or not out.stdout.strip():
        raise SystemExit(f"monitor failed ({out.returncode}): {out.stderr[:400]}")
    return out.stdout.replace("\r\n", "\n").rstrip("\n").split("\n")


def visible_len(line: str) -> int:
    return len(ANSI.sub("", line))


def frame(lines: list[str], columns: int, font: ImageFont.FreeTypeFont,
          pad: int = 22) -> Image.Image:
    cols = max([columns] + [visible_len(ln) for ln in lines])
    width = int(round(font.getlength("M") * cols)) + pad * 2
    line_h = int(font.size * 1.5)
    height = line_h * len(lines) + pad * 2
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    y = pad
    for line in lines:
        x = pad
        for text, color in parse(line):
            draw.text((x, y), text, font=font, fill=color)
            x += font.getlength(text)
        y += line_h
    return img


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--columns", type=int, default=96)
    ap.add_argument("--size", type=int, default=15, help="font size in px (default 15)")
    args = ap.parse_args(argv)

    font = ImageFont.truetype(str(font_path()), args.size)
    shots = [
        ("ok", False, 1800),
        ("quota", False, 2600),
    ]
    imgs, durations = [], []
    for scenario, errors, ms in shots:
        img = frame(capture(scenario, errors, args.columns), args.columns, font)
        imgs.append(img)
        durations.append(ms)
        print(f"  frame {len(imgs)}: {scenario}{' (errors)' if errors else ''} {img.size[0]}x{img.size[1]}")

    # every GIF frame must share one canvas size
    width = max(i.size[0] for i in imgs)
    height = max(i.size[1] for i in imgs)
    frames = []
    for img in imgs:
        canvas = Image.new("RGB", (width, height), BG)
        canvas.paste(img, (0, 0))
        frames.append(canvas.convert("P", palette=Image.Palette.ADAPTIVE, colors=64))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, optimize=True, disposal=2)
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KiB)")

    still = out.parent / "errors.png"
    img = frame(capture("errors", True, args.columns), args.columns, font)
    img.save(still)
    print(f"wrote {still} ({still.stat().st_size / 1024:.0f} KiB, {img.size[0]}x{img.size[1]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
