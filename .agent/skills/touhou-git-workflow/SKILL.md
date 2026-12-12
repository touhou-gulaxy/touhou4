---
name: touhou-git-workflow
description: Prepare commits, temporary commit comparisons, merges, and conflict reports for the Stellaris 4.6.0 Touhou mod. Use when staging changes, choosing a commit message, changing mod versions, temporarily checking another commit, or resolving conflicting edits.
---

# Touhou Git Workflow

## Commit Shape

Use:

```text
[job]: [short title]
```

Keep the title specific enough to identify the subsystem or user-visible change.
Examples:

```text
fix: restore first-contact effect tree
loc: merge arkship mount localisation
gfx: add arkship spinal module icons
```

Do not attach a version bump to every commit.

## Version Policy

- Bump the mod patch version for a large accumulated update.
- Bump the mod minor version when Stellaris receives a minor-version update.
- Ordinary fixes, script cleanup, assets, and localisation placeholders normally
  do not change the mod version.

## Temporary Comparisons

- Start by recording the original branch, `HEAD`, and full dirty state.
- On a clean worktree, use a detached checkout for commit comparisons.
- On a dirty worktree, preserve all tracked and untracked work with a reversible
  stash only when the caller requested the comparison.
- Never use `git reset --hard` or discard unknown work.
- Restore the original branch and verify `git status` afterward.

## Conflict Handling

Do not silently choose a side when both versions contain intended work.

1. Resolve only conflicts whose semantics are unambiguous.
2. For ambiguous conflicts, collect every affected file and the relevant
   function/block, not just a sample line.
3. Report conflicts to the developer with:
   - file path and approximate line/block;
   - source branch/side;
   - what each side changes;
   - the smallest decision needed to proceed.
4. Leave unrelated merge outcomes untouched.

When consolidating files, optimize for maintainability and inspect existing mod
examples before deciding ordering and ownership.

## Vanilla Overrides

Prefer minimal append-only patches. Copy or replace a large vanilla block only
when a smaller patch cannot express the behavior or would materially hurt
performance and maintainability. Summarize the reason in the commit or review
notes.
