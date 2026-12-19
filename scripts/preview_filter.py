#!/usr/bin/env python3
"""Generate a reproducible NoIR colour-filter comparison without uploading images."""

import argparse
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.color_filter import reduce_magenta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(args.image) as source:
        rgb = source.convert("RGB")
    panels = []
    for strength in (0, 0.5, 0.85, 1):
        start = time.perf_counter()
        corrected = reduce_magenta(rgb, strength)
        elapsed = (time.perf_counter() - start) * 1000
        name = f"magenta-{strength:g}.jpg"
        corrected.save(args.output_dir / name, quality=90)
        print(f"{name}: filter {elapsed:.1f} ms ({rgb.width}x{rgb.height})")
        corrected.thumbnail((800, 450))
        panel = Image.new("RGB", (800, 485), "#101a18")
        panel.paste(corrected, (0, 35))
        label = (
            "Originale"
            if strength == 0
            else f"Riduzione magenta {round(strength * 100)}%"
        )
        ImageDraw.Draw(panel).text((12, 10), label, fill="white")
        panels.append(panel)
    comparison = Image.new("RGB", (1600, 970))
    for index, panel in enumerate(panels):
        comparison.paste(panel, ((index % 2) * 800, (index // 2) * 485))
    comparison.save(args.output_dir / "comparison.jpg", quality=92)


if __name__ == "__main__":
    main()
