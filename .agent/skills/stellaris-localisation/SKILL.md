---
name: stellaris-localisation
description: Add, merge, move, or audit Stellaris 4.6.0 Touhou localisation files while preserving UTF-8 BOM, dynamic key references, maintainable file boundaries, and the project's Chinese-source/English-fallback policy. Use for YAML localisation edits rather than gameplay script formatting.
---

# Stellaris Localisation

Use this skill for files under `localisation/`, including triggered localisation,
history entries, moved keys, and placeholder text.

## Encoding and Language Policy

- Every localisation YAML must be UTF-8 with BOM.
- Simplified Chinese is the development and authoritative source language.
- English is the fallback used by other language files.
- Do not invent new translations during placeholder work. The external
  Paratranz project handles translation.
- When only adding an English fallback, preserve keys and dynamic expressions
  exactly; do not paraphrase them into a new translation.

Check BOM before and after edits:

```bash
head -c 3 localisation/simp_chinese/<file>.yml | od -An -tx1
```

The expected prefix is `ef bb bf`.

## Merging Files

Prefer maintainability over minimizing the number of files:

- Keep one coherent feature or database domain per file.
- Inspect existing project samples before choosing a destination.
- Preserve key ordering inside related blocks even if it increases diff size.
- Do not mix unrelated event, concept, component, and UI keys solely to reduce
  file count.
- When moving keys, search the entire repository before deleting the old
  location.

Useful checks:

```bash
rg -n '<localisation_key>' common events gfx interface localisation
git diff --check
```

## Dynamic Keys

Preserve Stellaris syntax exactly:

- `$KEY$` references another localisation or scripted variable.
- `£icon£` and formatting tags must remain intact.
- Triggered localisation keys keep their trigger structure and fallback key.
- Do not reorder placeholders when adapting text.

For bulk language fallback updates, use the project sync tool described in
`touhou-release`; do not manually translate all languages.

## Validation

- Confirm every new key has exactly one intended owner.
- Confirm all referenced keys resolve, or mark unresolved references explicitly.
- Confirm BOM on each edited YAML.
- Run CWTools/localisation diagnostics when available.
- Mark display/layout behavior runtime-unverified unless the relevant UI was
  opened in game.
