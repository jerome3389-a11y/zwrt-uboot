# ZWRT U-Boot restructure plan

Goal: modern project structure. Upstream FlyFish base stays the
functional source; structure is ours.

## Layout

zwrt-uboot/
  boards/            one dir per board: board.json (SoC, flash, ECC,
                     partitions, slots, button, recovery address),
                     dts/, defconfig notes
  web/               rescue page as real HTML/CSS/JS source files,
                     built into a C header at build time
  src/               our C changes only (failsafe UI layer),
                     overlaid onto pinned upstream at build time
  scripts/           check.py gates (board.json schema, web build,
                     artifact match), build entry
  .github/workflows/ build per board, pinned upstream, verified artifacts
  docs/              design.md, boards.md

## Rules

- HTML is HTML: edited as web files, generated header is a build
  artifact, never hand-edited.
- Board facts live in boards/<board>/board.json, single source;
  README/boards.md tables generated or checked against it.
- Upstream pinned by commit; overlay files listed in src/OVERLAY.md
  with upstream path each replaces.
- check.py gates run pre-push and at build start; empty = FAIL.
