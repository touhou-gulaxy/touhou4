---
name: stellaris-dds-icons
description: Create, compose, convert, and register Stellaris 4.6.0 DDS interface icons for the Touhou mod, including XCF layer extraction, transparent backgrounds, module templates, GFX sprite definitions, and BOM localisation. Use when producing or auditing icon assets rather than event artwork.
---

# Stellaris DDS Icons

Use this skill for interface icons, starbase modules, buildings, technologies,
traits, ascension perks, and text icons.

Read [.agent/sprite_icons_config.md](../../sprite_icons_config.md) before creating
a new icon family. The dimensions and encodings there are an initial audit for
manual review; the nearest vanilla asset and the target UI context take
precedence over a generic convention.

## Asset Workflow

1. Identify the target icon category and inspect at least one current project
   asset plus one vanilla 4.6.0 asset from the same category.
2. Preserve or create an editable source where practical: XCF, PSD, SVG, or a
   reproducible composition script.
3. Render at the final HUD size rather than relying on UI scaling.
4. Preserve transparency and do not leave a rectangular background unless the
   reference category intentionally uses one.
5. Composite weapon, building, and module foregrounds over the canonical project
   template when the established asset family uses a template.
6. Export DDS in the category's observed format. Default to one mip unless the
   nearest reference proves otherwise.
7. Register the sprite in the appropriate `.gfx` file and add any required
   localisation keys with UTF-8 BOM.
8. Validate dimensions, channels, file readability, and GFX/localisation pairing.

Useful verification:

```bash
identify -verbose <icon>.dds | \
  rg -i 'Geometry|Colorspace|Type|Compression|Filesize'
identify -format '%f %wx%h %[channels]\n' <icon>.dds
rg -n 'GFX_<sprite_name>|<loc_key>' gfx interface localisation
```

## Review Rules

- Do not infer DDS compression from file extension alone; inspect the header or
  ImageMagick metadata.
- Do not replace an established full-opacity icon with arbitrary alpha.
- Keep icon naming stable after GFX registration unless all references are moved
  together.
- Record uncertain format decisions in `.agent/sprite_icons_config.md` rather
  than silently standardizing unrelated assets.
- Visually inspect representative transparent and dark-background cases.
