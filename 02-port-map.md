# CR880x web U-Boot port — file-by-file port map

Base: **HW-B** (`ipq5018-h3c_rt3000-b`), with D's SHA-1 + debug commands
cherry-picked (rationale in `01-porting-analysis.md` §5). All paths are
relative to the cloned `h3c-nx30-uboot/` tree unless stated. Suggested
new identifiers are **proposals** (not in the source) — confirm them in
the port repo before building. Suggested build letter: `X` (any unused
letter; it is only a dispatch key + provenance label).

## Summary table

| # | File | Action | Notes |
|---|---|---|---|
| 1 | `build-release.sh` | EDIT | Add `X` letter case + extend the D-board nm symbol check |
| 2 | `u-boot-2016/configs/ipq5018_cr880x_defconfig` | NEW | Copy of HW-B defconfig + substitutions + D cherry-picks |
| 3 | `u-boot-2016/board/ipq5018/Kconfig` | EDIT | Add target to choice + COMMON/RELEASE gates |
| 4 | `u-boot-2016/arch/arm/dts/ipq5018-cr880x.dts` | NEW | Copy of HW-B DTS + CR880x identity + verified GPIOs |
| 5 | `u-boot-2016/arch/arm/dts/Makefile` | EDIT | Add one dtb line (asserted by build-release.sh) |
| 6 | `u-boot-2016/include/h3c_board_profile.h` | EDIT | Add CR880x label/family branch; split GPIO constants if GPIOs differ |
| 7 | `u-boot-2016/include/h3c_boot_policy.h` | EDIT | Add `H3C_BOOT_CR880X` to `h3c_boot_board` enum |
| 8 | `u-boot-2016/lib/h3c_boot_policy.c` | EDIT | Add `#elif` branch in `release_board()` **before** the `#else` |
| 9 | `u-boot-2016/lib/h3c_boot_policy_core.c` | EDIT | Add CR880x reset-GPIO case to `h3c_boot_reset_gpio()` |
| 10 | `u-boot-2016/failsafe/modules/Makefile` | EDIT | Extend B/D gates to the new target (buttons, boot-default) |
| 11 | `u-boot-2016/lib/rt3000_b_layout.c` + `include/rt3000_b_layout.h` | EDIT | **Largest change:** CR880x layout mode (single 116.5 MiB rootfs) |
| 12 | `u-boot-2016/board/qca/arm/common/cmd_bootqca.c` | EDIT | Slot resolver: route CR880x target through the generalized single-layout path |
| 13 | `u-boot-2016/failsafe/modules/firmware_rt3000_b.c` | EDIT | Firmware-write path: accept CR880x layout; drop/inert H3C OEM SHA catalog |
| 14 | `u-boot-2016/failsafe/modules/rt3000_b_metadata_core.c` | EDIT | Re-key the U-Boot install gate to the CR880x board identity |
| 15 | `u-boot-2016/failsafe/modules/metadata_rt3000_b.c` + `upgrade.c` | EDIT | Disable MIBIB/ptable web writes (keep MIBIB read-only) |
| 16 | `u-boot-2016/include/h3c_nand_catalog.h` | EDIT | Append one CR880x NAND row (once Q3 is answered) |
| 17 | `u-boot-2016/drivers/mtd/nand/qpic_nand.c` | EDIT (conditional) | Only if the CR880x NAND chip is absent from `qpic_serial_nand_params` |
| 18 | `release-tools/appsbl_packager.py` | EDIT (conditional) | Only to extend `--board` choices with the new letter |
| 19 | `u-boot-2016/board/qca/arm/ipq5018/ipq5018.c`, `clock.c`, `include/configs/ipq5018.h` | NO CHANGE (expected) | Shared family code + text bases already correct; revisit only for a board-specific quirk |
| 20 | `u-boot-2016/board/ipq5018/` (directory) | NO CHANGE | Contains only Kconfig — no board C directory to copy |

## Detail

### 1. `build-release.sh` — EDIT

Add a case arm (before the `esac`):

```sh
X) name="ipq5018-cr880x"; config="ipq5018_cr880x_defconfig"; target="CONFIG_TARGET_IPQ5018_CR880X"; machid="<CR880x SBL machid — Q1 TBD>" ;;
```

Extend the D-board `nm` symbol check to the new letter (or extend its
condition to `D|X`): the symbols `h3c_release_autoboot`,
`h3c_boot_recovery`, `h3c_boot_decide`, `h3c_boot_sample_reset`,
`h3c_boot_load_failed` must be present in the linked `u-boot`. No other
logic changes — NAND env handling, text bases, and the packager call are
board-agnostic.

### 2. `u-boot-2016/configs/ipq5018_cr880x_defconfig` — NEW

Copy `ipq5018_h3c_rt3000_b_defconfig`, then:

- `CONFIG_TARGET_IPQ5018_H3C_RT3000_B=y` →
  `CONFIG_TARGET_IPQ5018_CR880X=y`
- `CONFIG_DEFAULT_DEVICE_TREE="ipq5018-h3c_rt3000-b"` →
  `CONFIG_DEFAULT_DEVICE_TREE="ipq5018-cr880x"`
- `CONFIG_LOCALVERSION="-h3c-common4"` → e.g. `"-cr880x1"`
- `CONFIG_SYS_PROMPT="RT3000-B# "` → `"CR880X# "`
- **Add (cherry-picked from HW-D):** `CONFIG_CMD_NAND=y`,
  `CONFIG_CMD_PING=y`, `CONFIG_SHA1=y`, `CONFIG_CMD_HASH=y`.
  SHA-1 is the load-bearing one: the target kernel FIT hashes are
  crc32+sha1, and a B-pure build (SHA-1 off) risks failing FIT hash
  verification on the sha1 node.
- Keep: `CONFIG_FIT=y`, `CONFIG_FIT_VERBOSE=y`,
  `# CONFIG_FIT_SIGNATURE is not set` (unsigned FIT),
  `CONFIG_QPIC_SERIAL=y`, `CONFIG_NAND_FLASH=y`,
  `CONFIG_FAILSAFE_MAC_MANAGEMENT=y` (MAC from `0:APPSBLENV` — CR880x has
  the same partition at mtd10), `CONFIG_UBI_WRITE` **unset** (firmware
  writes go through the failsafe layer's checked windows, not the CLI).

A skeleton of this file (clearly marked initial/unverified) is in
`cr880x-board/ipq5018_cr880x_defconfig` in this work directory.

### 3. `u-boot-2016/board/ipq5018/Kconfig` — EDIT

- Add `config TARGET_IPQ5018_CR880X` to the `H3C hardware identity`
  choice, with `select H3C_DEFAULT_WEB` and a help text stating:
  IPQ5000 / QCA8337 / CR880x M79 A版. (The choice is exclusive; do NOT
  reuse B's target symbol — the target symbol drives `release_board()`,
  `h3c_board_profile.h`, and the failsafe Makefile gates.)
- Add the new symbol to the `H3C_IPQ5018_COMMON` default-y list and to
  the `H3C_RELEASE_SYSTEM_DEFAULT` depends list.
- Do NOT add a `H3C_CR880X_PRODUCTION_PORT` symbol unless D-style
  storage-port layering is wanted — not needed for a B-based port (B has
  no port symbol).

### 4. `u-boot-2016/arch/arm/dts/ipq5018-cr880x.dts` — NEW

Copy `ipq5018-h3c_rt3000-b.dts`, then:

- Identity: `host_name` / `model` → CR880x strings;
  `h3c,board-family` → e.g. `"CR880X"`; `compatible` →
  `"xiaomi,cr880x", "qca,ipq5018"` (unique; the `qca,ipq5018` fallback
  is what matters for driver matching).
- `machid` → CR880x SBL value (Q1, TBD).
- **Keep** `config_name = "config@mp02.1", "config-mp02.1"` — it matches
  the target kernel FIT exactly (see `03-boot-compatibility.md`).
- Verify-and-adjust (hardware facts, not copyable blindly): LED GPIOs,
  button GPIOs, switch port count / PHY addresses, UART pins, QSPI NAND
  pins (4–9, func 2), MDIO GPIOs, `switch_gpio`, `mac_pwr`. Sources:
  hzyitc ax3000 DTS first, hardware probing second.
- Keep the NAND node if QSPI pins match; adjust if they don't.

A skeleton (with TODO markers on every unverified value) is in
`cr880x-board/ipq5018-cr880x.dts` in this work directory.

### 5. `u-boot-2016/arch/arm/dts/Makefile` — EDIT

Add next to the H3C lines:

```
dtb-$(CONFIG_TARGET_IPQ5018_CR880X) += ipq5018-cr880x.dtb
```

This is asserted by `build-release.sh` (post-`olddefconfig` checks).

### 6. `u-boot-2016/include/h3c_board_profile.h` — EDIT

Add an `#elif defined(CONFIG_TARGET_IPQ5018_CR880X)` branch with
`H3C_BOARD_LABEL "CR880X"` / `H3C_BOARD_FAMILY "CR880X"`. If CR880x
button GPIOs differ from 34/38, split `H3C_RESET_GPIO` /
`H3C_WPS_GPIO` per-target here (currently shared constants).

### 7. `u-boot-2016/include/h3c_boot_policy.h` — EDIT

Add `H3C_BOOT_CR880X` to `enum h3c_boot_board`. Needed even if the
CR880x reset GPIO turns out to equal D's 34: an explicit enum value is
safer than relying on the `#else → D` fallthrough (see item 8).

### 8. `u-boot-2016/lib/h3c_boot_policy.c` — EDIT (critical)

`release_board()` is compile-time from the Kconfig target:

```c
A -> H3C_BOOT_A, RT3000_B -> H3C_BOOT_B, HW_C -> H3C_BOOT_C, #else -> H3C_BOOT_D
```

**Add `#elif defined(CONFIG_TARGET_IPQ5018_CR880X) return
H3C_BOOT_CR880X;` BEFORE the `#else`.** Without this, a CR880x build
silently inherits D's reset GPIO. If the CR880x reset GPIO differs from
D's 34, that silent inheritance is a live bug, not a cosmetic issue.

### 9. `u-boot-2016/lib/h3c_boot_policy_core.c` — EDIT

Add `case H3C_BOOT_CR880X: return <CR880x RESET GPIO — Q2 TBD>;` to
`h3c_boot_reset_gpio()`. Do NOT assume 34 — the CR880x reset GPIO is
unverified in this source.

### 10. `u-boot-2016/failsafe/modules/Makefile` — EDIT

Extend the B/D gates to the new target so the shared recovery core is
included:

- `buttons_rt3000_b.o` gate (line ~23): add
  `$(CONFIG_TARGET_IPQ5018_CR880X)` to the filter list, or create a
  `buttons_cr880x.c` if GPIOs/labels differ from B's.
- `boot_default_rt3000_b.o`, `mac_rt3000_b.o` gate (line ~38): same.
- `firmware_rt3000_b.o`, `metadata_rt3000_b.o`, `h3c_build_id.o`,
  `rt3000_mibib.o` gate (line ~32): COMMON-gated, so covered
  automatically once item 3 is done.
- `slots_rt3000_b.o` gate: COMMON-gated (automatic).

### 11. `u-boot-2016/lib/rt3000_b_layout.c` + `include/rt3000_b_layout.h` — EDIT (largest change)

The H3C layout module is hardcoded to H3C geometry (verified):

```c
RT3_ROOTFS_OFFSET 0x00900000
RT3_DUAL_SIZE     0x02800000   /* 40 MiB */
RT3_SINGLE_SIZE   0x05000000   /* 80 MiB */
```

Dual = `rootfs` + `rootfs_1`, 40 MiB each at `0x900000` / `0x3100000`;
single = one 80 MiB `rootfs` at `0x900000`; anything else →
`RT3_LAYOUT_UNSUPPORTED` → boot **and** firmware-write both refuse.
The CR880x merged partition (116.5 MiB single `rootfs`) matches
**neither** shape, so the H3C layout module, the firmware-write path,
and the boot-slot resolver all refuse it as-is.

Port work: generalize `rt3_layout_read()` (or add a CR880x layout mode)
to accept **one 116.5 MiB `rootfs` extent at the CR880x SMEM offset**,
and **keep the refuse-anything-else posture** (validate name +
geometry: 2048-byte page, 128 KiB PEB, PEB-aligned offset/size). The
page/PEB geometry itself matches the CR880x SPI NAND, so no change is
needed there. The slot resolver must read the extent from SMEM at
runtime (as `rt3000b_prepare_boot_slot()` does for H3C) — hardcoding a
flash offset in bootcmd is fragile and is NOT the final form (a literal
command is given in `04-merged-layout-decision.md` for manual/CLI
testing only).

### 12. `u-boot-2016/board/qca/arm/common/cmd_bootqca.c` — EDIT

Route the CR880x target through the generalized single-layout path in
`rt3000b_prepare_boot_slot()` (or an equivalent CR880x resolver). Notes:

- `rt3000b_prepare_boot_slot()` is compiled only under
  `CONFIG_TARGET_IPQ5018_H3C_RT3000_B` (plus A/C production and RAM
  variants) — **HW-D production is NOT in that list**, so D's slot logic
  is a different (storage-port) path. The CR880x defconfig must enable
  the code path that handles SINGLE layout — i.e. the RT3000_B-style
  prepare function, extended to the CR880x symbol. This is a second,
  independent reason (besides leanness) to base the port on HW-B.
- Keep verbatim: the NAND branch of `do_boot_unsignedimg()` (mtdids /
  mtdparts → `ubi part fs` → `ubi read 0x44000000 kernel` →
  `config_select()` → `bootm 0x44000000#config`), `CONFIG_DISABLE_SIGNED_BOOT`
  (unsigned FIT path), and `CONFIG_DISABLE_KERNEL64` **unset** (AArch64
  handoff compiled in). See `03-boot-compatibility.md`.
- Keep the release policy: RESET → recovery, failure → recovery, 3 s
  UART break, fixed recovery LAN (re-verify the LAN port mapping for
  the CR880x switch wiring — H3C uses `eth1`).

### 13. `u-boot-2016/failsafe/modules/firmware_rt3000_b.c` — EDIT

- Accept the CR880x layout in `fw_target_geometry()` (PEB-aligned
  offset/size within flash; page 2048, erase 128 KiB — already matching)
  and in the write-time layout re-validation (currently refuses on any
  layout change with 409 "layout changed since validation").
- **Drop or leave inert the H3C OEM firmware SHA-256 catalog**
  (`fw_catalog_match()`, `firmware_oem_catalog.h`): it does NOT block
  third-party FIT firmware — `fw_extract_input()` accepts three shapes
  in order: (1) raw UBI image, (2) H3C OEM package matching the catalog
  by size+SHA-256 (inner UBI extracted, own SHA-256 re-checked),
  (3) QSDK FIT containing a UBI image ("QSDK upgrade package (e.g.
  third-party firmware): write its one UBI image to the chosen slot;
  its flash script is never run"). An unknown `H3C_`-prefixed package is
  refused with 422 — but an OpenWrt FIT is not `H3C_`-prefixed and is
  not SHA-blocked. The catalog is simply irrelevant for CR880x and
  should be dropped or left inert — but the UBI validation and
  layout/geometry gates in the same file still apply.
- Keep: token-gated one-shot writes, `ubi_unidentified` raw-UBI path,
  the "never runs a firmware flash script" posture.

### 14. `u-boot-2016/failsafe/modules/rt3000_b_metadata_core.c` — EDIT (must replace)

The U-Boot (APPSBL) board-identity gate **must be replaced**:
`fdt_board()` checks the uploaded U-Boot ELF's embedded control FDT
`host_name` against `"H3C HW-A"` / `"H3C HW-B"` / `"H3C HW-C"` and the
machid (board 1 → `0x08040001`, board 2 → `0x08040000`, board 4 →
`0x08040101`); on mismatch it refuses (`-1`). A CR880x U-Boot (different
`host_name`, CR880x machid) would be refused as-is. Port: add a CR880x
board-name/machid entry (recommended: a CR880x-only allowlist, so a
stray H3C image cannot be flashed to a CR880x), not a blanket removal
of all checks. The ELF→MBN-v3 container rules in the same file (stripped
ARM ELF32, entry/load `0x4a920000`, one file-backed LOAD, `0x140000`
partition) are SoC-family facts, not H3C-brand facts, and carry over to
CR880x (APPSBL partitions are `0x140000` — verified from the device map).

### 15. `u-boot-2016/failsafe/modules/metadata_rt3000_b.c` + `upgrade.c` — EDIT

**Disable MIBIB/ptable web writes.** The metadata path offers
`RT3_MD_ART` (`0:ART`), `RT3_MD_CDT` (`0:CDT` + `0:CDT_1`), and
`RT3_MD_MIBIB` (`0:MIBIB`); the legacy `/upload` path offers
`art`/`cdt`/`ptable`. For the CR880x port: the MIBIB write kind and the
`ptable_write_supported` advertisement go away (the MIBIB read path
stays). Rationale: the already-merged table is the write target's
container; only UBI volumes inside `rootfs` are ever rewritten. The
merged-layout decision (no MIBIB change) is in
`04-merged-layout-decision.md`.

### 16. `u-boot-2016/include/h3c_nand_catalog.h` — EDIT

Append one row for the CR880x NAND chip once Q3 is answered (JEDEC ID +
model + spare + ECC). Field pattern (copy the closest row):
`profile_id "h3c-oem-<idhex>-128m-2k-sp<64|128>"`, `oem_model` /
`qpic_model`, `id[2]`, `134217728U`, `134217728U`, `2048U`, `64U`,
`131072U`, raw spare, ECC masks, source masks (a new source bit would be
needed if the Xiaomi source is none of A0/A1/B/D/C — the mask field is
a bitmask, but `build-release.sh` only admits `1|2|4|8|16`, and the
per-ECC source masks must include the chosen bit), kernel OOB fields,
`qpic_mtd_oob_ecc4/ecc8` (64/0 for sp64 rows, 64/80 for sp128 rows),
capabilities `0x3f` for a full 128 MiB row. Build with the four NAND env
vars. No change needed if — and only if — the CR880x chip exactly
matches an existing row (ID + model + spare + geometry); that must be
verified, not assumed.

### 17. `u-boot-2016/drivers/mtd/nand/qpic_nand.c` — EDIT (conditional)

Only if the CR880x NAND chip is absent from the QPIC descriptor table
(`qpic_serial_nand_params`): add a descriptor entry (ID, name,
page/erase/spare/ECC). Check first; if present, no change. A catalog row
alone is insufficient without this.

### 18. `release-tools/appsbl_packager.py` — EDIT (conditional)

Only if a new build letter is used: extend `--board`
`choices=("A","B","C","D")` with the new letter. No change to load
address / partition size (`0x4A920000` / `0x140000` already match the
CR880x APPSBL slots). No change if reusing an existing letter (not
recommended — mislabels provenance).

### 19–20. NO CHANGE (expected)

`board/qca/arm/ipq5018/ipq5018.c`, `clock.c`,
`include/configs/ipq5018.h` (shared family code, text bases
`0x4A920000` flash / `0x49A20000` RAM rescue, recovery LAN defaults),
and the `board/ipq5018/` directory (Kconfig only). Revisit only if
CR880x needs a board-specific quirk (e.g. different PHY reset, DDR size
override — note B/D carry no `ddr_size` in DTS; the SMEM RAM table is
authoritative).

## Out of scope for this map (flagged, not done)

- BootBridge (`tools/bootbridge`, `tools/bootbridge2`): **not reusable**
  for CR880x — every layer is H3C-stock specific (H3C official firmware
  SHA/size catalog, H3C stock web upgrade path, H3C HW-A/B/C/D board
  scheme including the ART FEM-flag B/D split, dual-slot BOOTCONFIG
  model). CR880x already has a (trigsoft) web U-Boot, so the first-install
  problem BootBridge solves does not arise in the same form; the port's
  install path is "flash the ported APPSBL to one slot from the existing
  rescue environment / SSH+initramfs route". Worth copying: its ideas
  (size+SHA pinning, backup-before-write, readback verification,
  refuse-on-unknown), not its code or catalogs.
- Web-UI branding (labels, page strings) — cosmetic, after the gates
  above are correct.
- Dual-slot/BOOTCONFIG logic for a second firmware slot — kept inert;
  introducing a second slot is a separate MIBIB project (see
  `04-merged-layout-decision.md`).
- Any FIT handoff verification against the 6.18 kernel — source review
  only here (see `03-boot-compatibility.md`); the proof is a real RAM
  boot test.
