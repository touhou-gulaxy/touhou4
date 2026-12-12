#!/usr/bin/env python3
"""Assemble the generated PNG layers into an XCF using GIMP 3 Python-Fu.

Run through GIMP:

  gimp -i --quit --batch-interpreter=python-fu-eval \
    -b 'exec(open("utils/design/assemble_special_leader_archive_layout.py").read())'
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("Gio", "2.0")

from gi.repository import Gio, Gimp  # noqa: E402


ROOT = Path(os.environ.get("SPTH_PROJECT_ROOT", Path.cwd())).resolve()
MANIFEST = Path("/tmp/spth_special_leader_archive_layers/manifest.json")
OUTPUT = ROOT / "gfx/interface/spth_ui/spth_special_leader_archive_layout.xcf"


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def add_layer(image: Gimp.Image, entry: dict) -> None:
    file = Gio.File.new_for_path(entry["file"])
    layer = Gimp.file_load_layer(Gimp.RunMode.NONINTERACTIVE, image, file)
    if layer is None:
        raise RuntimeError(f"Could not load layer: {entry['file']}")
    layer.set_name(entry["name"])
    offset = entry.get("offset")
    if offset:
        layer.set_offsets(int(offset[0]), int(offset[1]))
    layer.set_visible(bool(entry.get("visible", True)))
    image.insert_layer(layer, None, 0)


def main() -> None:
    manifest = load_manifest()
    image = Gimp.Image.new(
        int(manifest["width"]),
        int(manifest["height"]),
        Gimp.ImageBaseType.RGB,
    )
    image.set_resolution(72.0, 72.0)

    for entry in manifest["layers"]:
        add_layer(image, entry)

    # Guide lines mirror the layout spec and stay independent from layer visibility.
    for x in (32, 74, 254, 434, 614, 794, 974, 1126, 1168):
        image.add_vguide(x)
    for y in (20, 98, 142, 162, 320, 478, 620, 638, 708):
        image.add_hguide(y)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result = Gimp.file_save(
        Gimp.RunMode.NONINTERACTIVE,
        image,
        Gio.File.new_for_path(str(OUTPUT)),
        None,
    )
    if not result:
        raise RuntimeError(f"Could not save XCF: {OUTPUT}")
    print(f"Saved {OUTPUT}")


main()
