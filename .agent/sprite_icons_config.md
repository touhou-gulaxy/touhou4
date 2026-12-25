# Sprite and Icon Configuration

Status: initial project audit for manual review. These values describe the
Stellaris 4.6.0 assets at audit time, not a final universal standard. The
current project target is Stellaris 4.6.2 (2026-12-25); re-check these
measurements against 4.6.2 assets before relying on them.

## General Rules

- Target Stellaris 4.6.2 stable (default policy: latest stable release).
- Keep interface icons in sRGB with an alpha channel.
- Export at the size consumed by the UI; avoid relying on non-integer scaling.
- Inspect the nearest vanilla and project reference before changing dimensions or
  compression.
- Preserve an editable source or a reproducible composition/export command for
  generated icons.
- Register every sprite in `.gfx` and keep any linked localisation in UTF-8 with
  BOM.

## Observed Dimension Matrix

| Category | Project observation | Vanilla 4.6.0 observation | Initial guidance |
|---|---:|---:|---|
| Starbase/module icons | Mostly 58×58; a few legacy 56×56 | Predominantly 58×58 | Use 58×58 for new module and arkship icons unless the target slot proves otherwise |
| Buildings | Mostly 78×78; isolated 98×98 | Mostly 78×78; isolated 98×98 | 78×78 is the normal target; 98×98 is likely a special/full-cell case |
| Technologies | Mixed 52×52, 56×56, 58×58, and large artwork | Predominantly 52×52 | Use 52×52 for standard technology-card icons; retain large sizes only for deliberate full artwork |
| Leader traits | 44×44 common in the mod, with mixed legacy sizes | Predominantly 29×29 | Treat 44×44 versus 29×29 as pending manual review by trait UI context |
| Ascension perks | 52×60 | 52×60 | Use 52×60 |
| Text/event icons | Highly variable, including 400×225 | Variable | Preserve the dimensions required by the specific text/icon consumer |

## DDS Findings

- Standard uncompressed BGRA/RGBA 32-bit, one top-level mip is common in current
  module, building, and generated template assets.
- Some module icons use DXT5 with one mip. Do not assume every module icon must be
  uncompressed.
- The generated `*_spinal.dds` family is currently uncompressed 58×58 with one
  mip.
- `touhou_starbase_module_template.dds` is 58×58 and serves as the composition
  base for module artwork.
- Compression reported by a tool must be checked against the DDS header and the
  nearest category reference.

Useful inspection:

```bash
identify -verbose <icon>.dds | \
  rg -i 'Geometry|Colorspace|Type|Alpha|Compression|Filesize'
od -An -tx1 -v -N128 <icon>.dds
```

## Composition and Transparency

- Icons should read clearly on the dark Stellaris interface.
- Transparent corners and outside-shape pixels should remain transparent unless a
  template frame intentionally fills them.
- Preserve a readable silhouette at HUD size; do not rely on tiny internal
  details to identify a module.
- For template-composited weapon/module icons, keep the established base frame
  and place the foreground in its verified safe area.
- For building icons, preserve the category's transparent margins and use a
  visible base/shadow instead of a rectangular background.

## Naming

- Use lowercase ASCII keys except where an established component or weapon key
  must be preserved exactly.
- Keep category and variant order stable, for example:
  `arkship_<slot>_<weapon_key>_<variant>.dds`.
- GFX names should use the same semantic suffixes as the source path, with the
  required `GFX_` prefix.
- Do not rename an exported asset and leave stale GFX or script references.

## Pending Manual Review

- Whether new module icons should prefer DXT5 or uncompressed BGRA32.
- Whether mipmaps are required for categories other than the observed one-mip
  examples.
- Whether leader traits should standardize on the vanilla 29×29 or the mod's
  44×44 convention.
- Which technology outliers intentionally require large or non-square artwork.
- Exact safe-area and minimum-margin values for each category.
- Whether any category relies on premultiplied alpha or category-specific color
  profiles.
