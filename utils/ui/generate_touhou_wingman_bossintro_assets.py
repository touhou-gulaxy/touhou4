#!/usr/bin/env python3
"""Generate the DDS layers used by touhou_wingman_bossintro_ui.gui.

The line sprites are horizontal flipbooks because frameAnimatedSpriteType is
the only UI animation path in Stellaris that reliably starts when a custom
event window is shown.  The shader only animates the decorative backdrop.

Run from the repository root:

    python3 utils/ui/generate_touhou_wingman_bossintro_assets.py
"""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


OUT_DIR = Path("gfx/interface/spth_ui")

LINE_H_SIZE = (800, 32)
LINE_V_SIZE = (24, 600)
LINE_H_FRAMES = 10
LINE_V_FRAMES = 14

EMBLEM_SIZE = (160, 160)
BACKDROP_SIZE = (1280, 640)


def smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    """GLSL-style smoothstep that also accepts reversed edges."""
    if edge0 == edge1:
        return (value >= edge1).astype(np.float32)
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def star_polygon(
    center: tuple[float, float],
    points: int,
    outer_radius: float,
    inner_radius: float,
    rotation: float = -math.pi / 2,
) -> list[tuple[float, float]]:
    vertices: list[tuple[float, float]] = []
    for index in range(points * 2):
        radius = outer_radius if index % 2 == 0 else inner_radius
        angle = rotation + index * math.pi / points
        vertices.append(
            (
                center[0] + math.cos(angle) * radius,
                center[1] + math.sin(angle) * radius,
            )
        )
    return vertices


def make_emblem() -> Image.Image:
    """A stylised compass star with four small satellite stars."""
    scale = 4
    width, height = EMBLEM_SIZE
    canvas = Image.new("L", (width * scale, height * scale), 0)
    draw = ImageDraw.Draw(canvas)
    center = (width * scale / 2, height * scale / 2)

    long_star = star_polygon(center, 4, 46 * scale, 8.5 * scale, -math.pi / 2)
    short_star = star_polygon(center, 4, 34 * scale, 6.5 * scale, -math.pi / 4)
    draw.polygon(long_star, fill=255)
    draw.polygon(short_star, fill=255)
    draw.ellipse(
        (
            center[0] - 5 * scale,
            center[1] - 5 * scale,
            center[0] + 5 * scale,
            center[1] + 5 * scale,
        ),
        fill=255,
    )

    satellite_radius = 67 * scale
    satellite_outer = 10.5 * scale
    satellite_inner = 4.2 * scale
    for angle in (-math.pi / 2, 0, math.pi / 2, math.pi):
        satellite_center = (
            center[0] + math.cos(angle) * satellite_radius,
            center[1] + math.sin(angle) * satellite_radius,
        )
        draw.polygon(
            star_polygon(
                satellite_center,
                5,
                satellite_outer,
                satellite_inner,
                -math.pi / 2,
            ),
            fill=255,
        )

    sharp = canvas.resize(EMBLEM_SIZE, Image.Resampling.LANCZOS)

    # The source card uses a soft bloom rather than a hard white silhouette.
    tight_glow = sharp.filter(ImageFilter.GaussianBlur(2.2))
    wide_glow = sharp.filter(ImageFilter.GaussianBlur(6.0))

    sharp_alpha = np.asarray(sharp, dtype=np.float32) / 255.0
    tight_alpha = np.asarray(tight_glow, dtype=np.float32) / 255.0
    wide_alpha = np.asarray(wide_glow, dtype=np.float32) / 255.0
    alpha = np.clip(
        sharp_alpha + tight_alpha * 0.55 + wide_alpha * 0.30,
        0.0,
        1.0,
    )

    rgba = np.empty((EMBLEM_SIZE[1], EMBLEM_SIZE[0], 4), dtype=np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.round(alpha * 255.0).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def make_horizontal_frame(progress: float) -> Image.Image:
    width, height = LINE_H_SIZE
    y = np.arange(height, dtype=np.float32) + 0.5
    x = np.arange(width, dtype=np.float32) + 0.5

    distance_y = np.abs(y - height / 2.0)
    core = 1.0 - smoothstep(1.0, 2.4, distance_y)
    glow = 0.26 * np.exp(-((distance_y / 5.0) ** 2))
    profile = np.maximum(core, glow)

    end_fade = smoothstep(0.0, 18.0, x) * smoothstep(0.0, 18.0, width - x)
    base_alpha = profile[:, None] * end_fade[None, :]

    distance_x = np.abs(x - width / 2.0)
    half_width = width * 0.5 * progress
    reveal = 1.0 - smoothstep(half_width - 0.8, half_width + 0.8, distance_x)
    alpha = base_alpha * reveal[None, :]

    rgba = np.empty((height, width, 4), dtype=np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.round(np.clip(alpha, 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def make_vertical_frame(progress: float) -> Image.Image:
    width, height = LINE_V_SIZE
    y = np.arange(height, dtype=np.float32) + 0.5
    x = np.arange(width, dtype=np.float32) + 0.5

    distance_x = np.abs(x - width / 2.0)
    core = 1.0 - smoothstep(0.9, 2.2, distance_x)
    glow = 0.24 * np.exp(-((distance_x / 4.2) ** 2))
    profile = np.maximum(core, glow)

    # Source card: short horizontal caps at both ends of each vertical rule.
    cap_profile = np.maximum(
        1.0 - smoothstep(0.0, 3.5, y),
        1.0 - smoothstep(0.0, 3.5, height - y),
    )
    cap_x = smoothstep(0.0, 2.5, x) * smoothstep(0.0, 2.5, width - x)
    alpha_profile = np.maximum(
        profile[None, :],
        cap_profile[:, None] * cap_x[None, :],
    )

    distance_y = np.abs(y - height / 2.0)
    half_height = height * 0.5 * progress
    reveal = 1.0 - smoothstep(half_height - 0.8, half_height + 0.8, distance_y)
    alpha = alpha_profile * reveal[:, None]

    rgba = np.empty((height, width, 4), dtype=np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.round(np.clip(alpha, 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def make_line_sheet(
    make_frame: Callable[[float], Image.Image],
    frame_size: tuple[int, int],
    frame_count: int,
    blank_frames: int,
) -> Image.Image:
    width, height = frame_size
    sheet = Image.new("RGBA", (width * frame_count, height), (0, 0, 0, 0))
    reveal_frames = frame_count - blank_frames
    for index in range(reveal_frames):
        progress = (index + 1) / reveal_frames
        sheet.paste(
            make_frame(progress),
            ((index + blank_frames) * width, 0),
        )
    return sheet


def make_backdrop() -> Image.Image:
    width, height = BACKDROP_SIZE
    x = np.arange(width, dtype=np.float32) + 0.5
    y = np.arange(height, dtype=np.float32) + 0.5
    center_x = width / 2.0
    center_y = height * 0.48

    dx = (x - center_x) / (width * 0.50)
    dy = (y - center_y) / (height * 0.52)
    distance = np.sqrt(dx[None, :] ** 2 + dy[:, None] ** 2)

    alpha = 0.24 * (1.0 - smoothstep(0.18, 0.98, distance))
    # Keep the whole rectangle's corners transparent and fade the top/bottom.
    edge_y = smoothstep(0.0, 70.0, y) * smoothstep(0.0, 70.0, height - y)
    alpha *= edge_y[:, None]

    rgba = np.empty((height, width, 4), dtype=np.uint8)
    rgba[..., 0] = 2
    rgba[..., 1] = 5
    rgba[..., 2] = 10
    rgba[..., 3] = np.round(np.clip(alpha, 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def save_dds(image: Image.Image, filename: str) -> None:
    path = OUT_DIR / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="DDS")
    print(f"wrote {path} ({image.width}x{image.height}, {image.mode})")


def main() -> None:
    save_dds(make_emblem(), "touhou_wingman_bossintro_emblem.dds")

    horizontal_sheet = make_line_sheet(
        make_horizontal_frame,
        LINE_H_SIZE,
        LINE_H_FRAMES,
        blank_frames=2,
    )
    save_dds(horizontal_sheet, "touhou_wingman_bossintro_line_h.dds")

    vertical_sheet = make_line_sheet(
        make_vertical_frame,
        LINE_V_SIZE,
        LINE_V_FRAMES,
        blank_frames=6,
    )
    save_dds(vertical_sheet, "touhou_wingman_bossintro_line_v.dds")

    save_dds(make_backdrop(), "touhou_wingman_bossintro_backdrop.dds")


if __name__ == "__main__":
    main()
