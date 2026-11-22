# CR880x web U-Boot port — analysis + initial board files

**Status: analysis only. Nothing here has been built, flashed, or tested
on hardware. Do not flash anything from this directory.**

Port source: FlyFish-go/H3C-NX30-Uboot (cloned to `h3c-nx30-uboot/`,
HEAD `e904e67f`, 2026-10-31; U-Boot tree in `u-boot-2016/`).
Port target: **Xiaomi CR880x, M79 A版 — SoC IPQ5000 (NOT IPQ5018),
switch QCA8337, SPI NAND 128 MiB, merged layout (single firmware
partition 116.5 MiB named `rootfs`), stock SBL untouched.**
Port base: **H3C HW-B** (IPQ5000 + QCA8337), with HW-D's SHA-1 + debug
commands cherry-picked. HW-A is the wrong base (IPQ5018, external DDR).

## Documents

1. [`01-porting-analysis.md`](01-porting-analysis.md) — H3C build
   system + board structure summary (toolchain per BUILDING.md, how
   boards are defined, where NAND/GPIO/board-detect live), HW-B vs
   HW-D vs HW-A, NAND catalog, open questions Q1–Q6.
2. [`02-port-map.md`](02-port-map.md) — file-by-file port map: exactly
   which H3C files to copy/modify for CR880x (defconfig, board
   directory, NAND profile, GPIO/LED/button, machid/board detection,
   web UI, bootcmd), with the largest change identified (layout
   generalization) and BootBridge ruled out as non-reusable.
3. [`03-boot-compatibility.md`](03-boot-compatibility.md) — boot
   compatibility check with quoted code: FIT handling and the
   AArch64-via-monitor handoff (verdict: YES, with conditions), the
   full boot flow, TFTP + rescue-page initramfs (the first-test
   vehicle), the web rescue operations inventory, and the five
   H3C-specific checks that must be removed/adapted.
4. [`04-merged-layout-decision.md`](04-merged-layout-decision.md) —
   merged-layout decision: **keep the current merged layout, no MIBIB
   change**, and the exact bootcmd for loading the kernel from the
   merged `rootfs` partition's `kernel` UBI volume.
5. [`05-build-plan.md`](05-build-plan.md) — build plan (ordered
   steps, toolchain, expected outputs: `appsbl.mbn`-style APPSBL
   binary) + risks + the one-slot-first flash safety plan (flash the
   ported U-Boot to only ONE APPSBL slot first, keep trigsoft in the
   other slot as fallback).

## Initial board files (skeletons — clearly marked, not yet built)

- [`cr880x-board/ipq5018_cr880x_defconfig`](cr880x-board/ipq5018_cr880x_defconfig)
  — defconfig skeleton (HW-B base + HW-D cherry-picks).
- [`cr880x-board/ipq5018-cr880x.dts`](cr880x-board/ipq5018-cr880x.dts)
  — control DTS skeleton (HW-B structure verbatim, CR880x identity,
  TODO markers on every unverified value).

## Agent notes (working papers, already synthesized into 01–05 above)

- [`agent-a-build-board-notes.md`](agent-a-build-board-notes.md) — build
  system + board structure + NAND + GPIO/machid analysis.
- [`agent-b-boot-web-notes.md`](agent-b-boot-web-notes.md) — web UI +
  bootcmd + FIT/handoff analysis.

## Conventions

- **Verified** = read in the source tree (path + line quoted where it
  matters). **Inferred** = a conclusion drawn from verified code,
  marked as such.
- Open questions Q1–Q6 (CR880x SBL machid, GPIOs, NAND chip, identifiers,
  SMEM rootfs offset, switch mapping) block a real port build and are
  not answerable from the H3C source. They are listed in
  `01-porting-analysis.md` §10 and gated in `05-build-plan.md` Phase 0.
