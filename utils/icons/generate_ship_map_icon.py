#!/usr/bin/env python3
"""Build a 16-frame spth ship map-icon sprite sheet from a map flag.

The layout matches the existing ``GFX_spth_ship_icon_type_*`` family:

* 16 horizontal 32x32 frames
* four colours per row (green, yellow, cyan, red)
* two dim rows followed by two bright rows
* the badge palette and the round 20x20 backing are taken from the
  ``spth_ship_icon_type_gensokyo`` reference textures

The flag is fitted to 22x22 and composited over that badge.  Its own
artwork supplies the luminance while the badge supplies the colour.  This
keeps the silhouette and internal detail of the flag, the same way the
existing Lunar Capital and Gensokyo icons were prepared.

Usage:
    python3 utils/icons/generate_ship_map_icon.py \
        flags/touhousp/map/makai_white.dds spth_ship_icon_type_makai_white
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
ICON_DIR = ROOT / "gfx/interface/icons/ship_classes"
REFERENCE = "spth_ship_icon_type_gensokyo"
FRAME = 32
FRAMES = 16
FLAG_SIZE = 22
FLAG_POS = (5, 8)  # top-left in the 32x32 frame


def extract_palette() -> list[tuple[tuple[int, int, int], tuple[int, int, int]]]:
    """Return (base, shadow) colours for every frame of the reference sheet."""
    data = np.asarray(Image.open(ICON_DIR / f"{REFERENCE}.dds").convert("RGBA"))
    palette = []
    for index in range(FRAMES):
        frame = data[:, index * FRAME : (index + 1) * FRAME]
        opaque = frame[frame[:, :, 3] > 200]
        colours = Counter(tuple(int(v) for v in px) for px in opaque[:, :3])
        top = sorted(colours.most_common(2), key=lambda item: sum(item[0]))
        if len(top) < 2:
            raise RuntimeError(f"reference frame {index} does not have two palette colours")
        shadow, base = top[0][0], top[1][0]
        palette.append((base, shadow))
    return palette


def build_sheet(
    source: Image.Image,
    palette: list[tuple[tuple[int, int, int], tuple[int, int, int]]],
    variant: str,
) -> Image.Image:
    reference = Image.open(ICON_DIR / f"{REFERENCE}{variant}.dds").convert("RGBA")
    reference_alpha = np.asarray(reference)[:, :, 3].astype(np.float32) / 255.0

    flag = np.asarray(source.resize((FLAG_SIZE, FLAG_SIZE), Image.LANCZOS)).astype(np.float32)
    luminance = flag[:, :, :3].mean(axis=2) / 255.0
    flag_alpha = flag[:, :, 3] / 255.0

    out = np.zeros((FRAME, FRAME * FRAMES, 4), dtype=np.uint8)
    for index, (base, shadow) in enumerate(palette):
        disc_alpha = reference_alpha[:, index * FRAME : (index + 1) * FRAME]
        base_rgb = np.asarray(base, dtype=np.float32) / 255.0
        shadow_rgb = np.asarray(shadow, dtype=np.float32) / 255.0

        overlay_rgb = np.zeros((FRAME, FRAME, 3), dtype=np.float32)
        overlay_alpha = np.zeros((FRAME, FRAME), dtype=np.float32)
        x, y = FLAG_POS
        overlay_rgb[y : y + FLAG_SIZE, x : x + FLAG_SIZE] = (
            shadow_rgb[None, None, :] * luminance[:, :, None]
        )
        overlay_alpha[y : y + FLAG_SIZE, x : x + FLAG_SIZE] = flag_alpha

        alpha = overlay_alpha + disc_alpha * (1.0 - overlay_alpha)
        premultiplied = (
            overlay_rgb * overlay_alpha[:, :, None]
            + base_rgb[None, None, :] * disc_alpha[:, :, None] * (1.0 - overlay_alpha[:, :, None])
        )
        rgb = np.divide(
            premultiplied,
            alpha[:, :, None],
            out=np.zeros_like(premultiplied),
            where=alpha[:, :, None] > 0,
        )

        frame = np.dstack((rgb, alpha))
        out[:, index * FRAME : (index + 1) * FRAME] = np.clip(
            np.round(frame * 255.0), 0, 255
        ).astype(np.uint8)

    return Image.fromarray(out, "RGBA")


def save_dds(image: Image.Image, destination: Path) -> None:
    magick = shutil.which("magick") or shutil.which("convert")
    if magick is None:
        raise RuntimeError("ImageMagick (magick or convert) is required")
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "sheet.png"
        image.save(png)
        subprocess.run(
            [
                magick,
                str(png),
                "-define",
                "dds:compression=none",
                "-define",
                "dds:mipmaps=0",
                str(destination),
            ],
            check=True,
        )


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2

    source_path = Path(sys.argv[1])
    name = sys.argv[2]
    if not source_path.is_file():
        print(f"source flag not found: {source_path}", file=sys.stderr)
        return 1

    source = Image.open(source_path).convert("RGBA")
    palette = extract_palette()
    for variant in ("", "_cloaked", "_mixed"):
        sheet = build_sheet(source, palette, variant)
        destination = ICON_DIR / f"{name}{variant}.dds"
        save_dds(sheet, destination)
        print(
            f"wrote {destination.relative_to(ROOT)} "
            f"({sheet.width}x{sheet.height}, {FRAMES} frames)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
