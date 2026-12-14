# CR880x web U-Boot port — BUILD REPORT (07)

> **UNTESTED / NOT FLASHED.** This build has never run on hardware. Nothing in
> this directory may be flashed without the explicit flash decision described
> in §8. The output files are build artifacts only.

## 0. Result

- **BUILD SUCCESS.** `./build-release.sh X` exited 0 on attempt 14
  (2026-11-03 ~11:50 CST). Attempts 1–13 failed and were fixed iteratively;
  the full iteration is in §3 and the per-attempt logs `build-cr880x-N.log`
  (failed intermediate out-dirs were removed; all logs kept).
- Output dir: `build-out-cr880x-14/` (under
  `~/workspace/projects/cr880x-web-uboot-port/`).
- Outputs:
  - `appsbl.mbn` — 627,864 bytes,
    sha256 `ee54e6f0ba26ed5cf8679d97b7d3563d64e8e117a9421b523c29418b3b1cb104`.
  - `appsbl.partition.bin` — exactly 1,310,720 bytes (0x140000 = CR880x APPSBL
    slot size), sha256
    `7049218aea11a7874443e61099266d131accb761bcb2d77161aa18a96fa44771`.
  - The partition image's head equals the MBN byte-for-byte and its tail is
    all 0xFF padding (verified). NOTE: the MBN itself is 627,864 bytes, not
    0x140000 — the 0x140000 figure is the padded partition image (the slot
    image), which is what gets flashed; the MBN fits the slot with room to
    spare. The packager rejects (never truncates) an oversize MBN.
- ELF: `h3c-hw-x-common-release.elf` (6,458,376 B) /
  `h3c-hw-x-common-release.strip.elf` (616,712 B), `ipq5018-cr880x.packed.dtb`
  (1,421 B), `dtb_combined.bin` (4,976 B), `build.config`, `toolchain.txt`,
  `provenance.json` (board X, source e904e67f, embedded_git_dirty false,
  hardware_validation NOT_EXECUTED, installation_status "offline candidate
  only"), `SHA256SUMS` (matches independently computed hashes).

## 1. Target (verified, not re-derived)

Xiaomi CR8808, M79 A版, SoC IPQ5000, switch QCA8337, SPI NAND 128MiB
ESMT F50D1G41LB (Mfr 0xc8 / Chip 0x11, page 2048, erase 128KiB, spare 64),
merged layout (single rootfs 116.5MiB at offset 0xA80000), SBL machid
0x08040000 (confirmed from device fw_printenv), target kernel FIT config
`config@mp02.1` (aarch64 OpenWrt 6.18, gzip, crc32+sha1, unsigned).

## 2. Source base and working copies

- Pristine clone: `h3c-nx30-uboot/` (FlyFish-go/H3C-NX30-Uboot, HEAD
  `e904e67f3775bb5711c9c89b6f4cb44ead49e17d`, 2026-10-31). KEPT PRISTINE —
  verified: no `cr880x` files under its `configs/`; all port edits went into
  the build copy only.
- Build copy: `cr880x-uboot-build/` (copy excluding `.git` and `staging_dir`).
- Build script invocation (from `cr880x-uboot-build/`):
  `CROSS_COMPILE=<sdk>/staging_dir/toolchain-arm_cortex-a7+neon-vfpv4_gcc-8.4.0_musl_eabi/bin/arm-openwrt-linux- SOURCE_REVISION=e904e67f3775bb5711c9c89b6f4cb44ead49e17d ./build-release.sh X <absolute-out-dir>`
- `SOURCE_REVISION` is the clone HEAD (the tree is that revision PLUS the port
  changes in §5; the script forces `embedded_git_dirty=false`, so this report
  is the honest record of the delta).
- `SOURCE_DATE_EPOCH`: default (1792195200) kept for reproducibility.
- `KCFLAGS` prefix-map: NOT passed. Decision: keep the build exactly as the
  script defines it (the script already pins KBUILD_BUILD_USER/HOST/TIMESTAMP);
  debug paths in the ELF will contain the sandbox path, harmless for a
  U-Boot binary.
- No NAND profile env vars were passed (no profile pin): the CR880x chip's
  JEDEC ID is unique in the QPIC table, so no pin is needed (see §5 item 19).

## 3. Toolchain (verified)

- OpenWrt 21.02.7 ipq40xx SDK:
  `openwrt-sdk-21.02.7-ipq40xx-generic_gcc-8.4.0_musl_eabi.Linux-x86_64.tar.xz`
  (96.6 MiB), from https://downloads.openwrt.org/releases/21.02.7/targets/ipq40xx/generic/
  (filename + sha256 confirmed from the official directory listing).
- Downloaded sha256: `df6510f055ab90635aa0d80e6974df38f36c76a75dfa2aba027854a9a126002c`
  = official listing value.
- Extracted to `toolchain-sdk/openwrt-sdk-21.02.7-ipq40xx-generic_gcc-8.4.0_musl_eabi.Linux-x86_64/`.
- Version output: `arm-openwrt-linux-gcc (OpenWrt GCC 8.4.0 r16847-f8282da11e) 8.4.0`,
  `GNU ld (GNU Binutils) 2.34`, toolchain dir
  `toolchain-arm_cortex-a7+neon-vfpv4_gcc-8.4.0_musl_eabi`, prefix
  `arm-openwrt-linux-` (symlinks to muslgnueabi binaries), default
  `-march=armv7ve+simd -mfloat-abi=hard -mfpu=neon-vfpv4`.
- The clone's `staging_dir` GCC 5.2.0 was NOT used (explicitly forbidden).
- Host `dtc` (device-tree compiler) was MISSING on first attempt: the build
  resolved the config and started `DTC arch/arm/dts/ipq5018-cr880x.dtb`, then
  failed with `/bin/sh: 1: dtc: not found` (Error 127). Fix: installed host
  package `device-tree-compiler` 1.7.0 (`/usr/bin/dtc`, `Version: DTC 1.7.0`)
  via apt (a stale pre-compaction `apt-get update` had to be killed first;
  the mirror had partial fetch failures but the azure mirror served the
  package). Host glibc is 2.39, which provides strlcpy/strlcat natively — the
  build script's libbsd probe succeeds without libbsd (no libbsd install
  needed).
- Build iteration (attempt → failure → fix; logs `build-cr880x-N.log`):
  1. missing host `dtc` → installed device-tree-compiler 1.7.0.
  2. `dtbtable.S` garbage: the Makefile.lib machid extractor runs
     `grep machid` over the DTS text, and the DTS header/body comments
     mentioned "machid" five times → the extractor concatenated comment words
     into a giant bogus machid. Fix: reworded all DTS comments to avoid the
     literal string "machid" (only the real `machid = <0x08040000>;` line
     matches now). Applied to BOTH the build-tree DTS and the `cr880x-board/`
     skeleton so a re-copy cannot reintroduce the trap. (The H3C DTS files
     never mention machid in comments, which is why upstream never hit this.)
  3. `failsafe.c`: (a) my own comment contained `/*` inside a `/* */`
     comment (nested comments do not exist in C) → reworded; (b) the legacy
     write functions became unused for CR880X → excluded them with the
     B-style guard (see §5 item 17e).
  4.–7. `failsafe.c` legacy-subsystem cascade: helpers used ONLY by the
     excluded legacy writers were flagged one layer at a time
     (print_upgrade_hint, make_gpt_write_cmd, get_nand_writable_data_size,
     failsafe_run_command_list, failsafe_run_command_capture, _add_cmd_to_list,
     handle_command_too_long, handle_too_many_commands,
     handle_run_command_failed, failsafe_run_command) → each got the same
     B-style exclusion guard. `failsafe_run_command`'s siblings that ARE used
     elsewhere were left alone.
  8. Link: `rt3_fw_write_window_open/close`, `rt3_named_nand_write_window_open`,
     `failsafe_env_set_persistent` undefined → the QPIC write-window
     implementations (qpic_nand.c production region) and the env persistent
     mutation block (env.c) were B-gated. Added CR880X to both.
  9. `qpic_nand.c`: the newly compiled window code needs `rt3000_b_layout.h`,
     `rt3000_b_fw_core.h`, `rt3000_b_fw_write.h`, `smem.h` → added CR880X to
     both include gates.
  10.–11. `env.c`: the B-style env web UI comes as a gated set (search.h
     include, append_entry, RAM read path, mutation block, info/list/set/
     unset/reset/restore handlers, registration). Added CR880X to gates 26,
     37, 184, 234, 513, 568, 607, 684, 732, 763, 836, 903, plus the five
     negative (generic-fallback) gates 134, 596, 674, 752, 817 — the positive
     and negative gates must move together, or handlers get B bodies with
     generic declarations (unused variables) or generic bodies with B
     declarations (undeclared variables). One env.c edit initially hit the
     wrong occurrence (line 23 instead of 234) and was reverted before
     re-applying at 234.
  12.–13. `env.c` restore handler needs `rt3_nand_env_tail_matches`
     (APPSBLENV protected-tail check) → added CR880X to the `rt3000_b_env.h`
     include gate (env.c:23) and to ALL five B gates in `common/env_nand.c`
     (26, 143, 179, 201, 391) so CR880X gets the full B-style NAND env
     implementation and skips the generic one (avoiding duplicate symbols).
  14. SUCCESS (exit 0).

## 4. Resolved .config (verified from the first attempt's build dir)

- `CONFIG_TARGET_IPQ5018_CR880X=y`, `CONFIG_H3C_IPQ5018_COMMON=y`,
  `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y` (forced by the script),
  `CONFIG_DEFAULT_DEVICE_TREE="ipq5018-cr880x"`.
- `CONFIG_SHA1=y`, `CONFIG_CMD_HASH=y`, `CONFIG_CMD_NAND=y`,
  `CONFIG_CMD_PING=y` (HW-D cherry-picks).
- `CONFIG_FIT=y`, `CONFIG_FIT_VERBOSE=y`, `# CONFIG_FIT_SIGNATURE is not set`
  (unsigned FIT), `# CONFIG_UBI_WRITE is not set` (firmware writes go through
  the failsafe layer, not UBI CLI commands).
- `CONFIG_SYS_PROMPT="CR880X# "`, `CONFIG_LOCALVERSION="-cr880x1"`.

## 5. Every change made (file + what + why)

All paths are relative to `cr880x-uboot-build/` unless noted. The H3C
dual/single branches are untouched except where explicitly stated.

1. `build-release.sh` — added board letter `X` (name `ipq5018-cr880x`,
   config `ipq5018_cr880x_defconfig`, target `CONFIG_TARGET_IPQ5018_CR880X`,
   machid `0x08040000`); extended the nm symbol check from D-only to D|X;
   usage line updated to `A|B|C|D|X`.
2. `u-boot-2016/configs/ipq5018_cr880x_defconfig` — copied from
   `cr880x-board/` (HW-B base + SHA1/CMD_HASH/CMD_NAND/CMD_PING); stale
   header comments fixed (Q1 machid confirmed 0x08040000, Q3 NAND resolved).
3. `u-boot-2016/board/ipq5018/Kconfig` — added
   `config TARGET_IPQ5018_CR880X` (selects H3C_DEFAULT_WEB); added the symbol
   to `H3C_IPQ5018_COMMON` default-y and to `H3C_RELEASE_SYSTEM_DEFAULT`
   depends. No CR880X production-port symbol (a B-based port needs none).
4. `u-boot-2016/arch/arm/dts/ipq5018-cr880x.dts` — copied from
   `cr880x-board/` (host_name CR880X, model "Xiaomi CR880X (M79)",
   `h3c,board-family` NAME kept, value "CR880X", compatible
   "xiaomi,cr880x", machid 0x08040000, config_name "config@mp02.1",
   RESET 25 / WPS 23 active-low, LEDs 19/17/22/20 active-high, UART 28/29,
   QSPI 4–9, MDIO 36/37, switch reset 26, WCSS reset 27, switch_port_count 4,
   switch_phy_address <0 1 2 3>); stale header comments fixed; `mac_pwr`
   stays TODO (driver default, not boot-critical).
5. `u-boot-2016/arch/arm/dts/Makefile` — added
   `dtb-$(CONFIG_TARGET_IPQ5018_CR880X) += ipq5018-cr880x.dtb` (asserted by
   the script).
6. `u-boot-2016/include/h3c_board_profile.h` — split RESET/WPS per target
   (CR880X 25/23, else 34/38); added CR880X label/family branch. Load-bearing:
   `failsafe/modules/buttons_rt3000_b.c` reads these constants, not only the
   DTS `/keys` node.
7. `u-boot-2016/include/h3c_boot_policy.h` — added `H3C_BOOT_CR880X` to
   `enum h3c_boot_board`.
8. `u-boot-2016/lib/h3c_boot_policy.c` — added the CR880X branch to
   `release_board()` BEFORE the `#else → D` fallthrough. CRITICAL: without
   it the build would silently inherit D's reset GPIO (34).
9. `u-boot-2016/lib/h3c_boot_policy_core.c` — `h3c_boot_reset_gpio()`:
   added `case H3C_BOOT_CR880X: return 25;`.
10. `u-boot-2016/failsafe/modules/Makefile` — added CR880X to the buttons
    gate, the boot_default gate, and the MAC gate (so CR880X gets
    `mac_rt3000_b.o`, the COMMON-aware MAC module); added
    `ccflags-$(CONFIG_TARGET_IPQ5018_CR880X) += -DRT3_METADATA_CR880X`.
11. `u-boot-2016/failsafe/failsafe.c` — added CR880X to the buttons handler
    registration gate and the boot_default handler registration gate (else
    the compiled modules' handlers never register and the web endpoints 404).
12. `u-boot-2016/include/rt3000_b_layout.h` + `u-boot-2016/lib/rt3000_b_layout.c`
    — THE LARGEST CHANGE, the CR880x layout mode:
    - New `RT3_LAYOUT_CR880X`; constants `RT3_CR880X_ROOTFS_OFFSET
      0x00A80000`, `RT3_CR880X_ROOTFS_SIZE 0x07480000`, 18-entry prefix,
      19-entry total.
    - `cr880x_prefix[]`: the 15-entry H3C prefix verbatim + bdata
      (0x900000/0x80000), crash (0x980000/0x80000), crash_log
      (0xA00000/0x80000). Verified against the device's /proc/mtd (merged)
      and the stock table (mtd0–mtd17 identical in both layouts).
    - `rt3_cr880x_prefix_extent_matches()` with the same dual-copy peer-swap
      pairs (QSEE, DEVCFG, CDT, APPSBL); bdata/crash/crash_log have no peer.
    - `rt3_resolve_table()`: in the no-rootfs_1 branch, the CR880X shape is
      checked FIRST (offset+size both differ from H3C single, so the order is
      belt-and-braces, not load-bearing); CR880X requires exactly 19 entries
      and matches every non-rootfs entry against the 18-entry prefix only
      (NO trailing parts, NO rootfs_1). H3C DUAL/SINGLE branches untouched.
    - `rt3_layout_default_target()` + `rt3_layout_linux_mtd_alias()`:
      CR880X branches (selector 0, count 1, name "rootfs", offset/size match;
      alias rejects raw "rootfs_1" for CR880X).
    - `rt3_layout_mode_name()`: CR880X → "cr880x".
    - Common validation (magic, version 3–4, ≤32 parts, NAND/QSPI-NAND flash
      type, 128MiB size, 128KiB erase, 2KiB write, name/attr/dupe/overlap
      checks, PEB-unit offsets/sizes) reused as-is. NOTE: the SMEM attr
      pattern check is H3C-derived; if the device's SMEM attr low bits differ
      from H3C's, the resolver fails CLOSED (recovery page, visible via
      webterm/syslog — not a brick) and a follow-up change can relax the attr
      mask for CR880X only. This is unprovable without the device.
13. `u-boot-2016/board/qca/arm/common/cmd_bootqca.c` —
    - Added CR880X to the include gate and the rt3000b block gate.
    - Added `CR880X_ROOTFS_BOOTARGS` =
      `ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs` (the running
      cmdline's LAST root= wins; trigsoft's stored `ubi.mtd=rootfs_1` +
      36MiB fs @ 0x2e80000 are stale dual-slot leftovers and were NOT copied).
    - `rt3000b_prepare_boot_slot()`: CR880X routes to the single-extent path
      (target "rootfs", `rt3_layout_find`) IGNORING BOOTCONFIG — dual-slot /
      BOOTCONFIG logic stays inert for CR880X.
    - The B-only FIT-bootargs block is left B-only: for CR880X, `fit_bootargs`
      stays NULL, so `fsbootargs` (CR880X_ROOTFS_BOOTARGS) is used as-is — no
      stacking, no FIT-bootargs override. (If the 6.18 FIT carries
      conflicting bootargs, they are ignored; the first RAM boot will reveal
      any mismatch. Final cmdline = CONFIG_BOOTARGS console + fsbootargs +
      rootwait + h3c.boot_slot/size.)
    - Added CR880X to the do_bootipq ECC-gate/prepare gate (load-bearing: without
      it, bootipq never calls prepare_boot_slot). The `bootipq` command gets a
      CR880X-specific help string (merged single rootfs extent).
    - The HW-C FIT-profile classifier function is C/D-gated and compiled OUT
      for CR880X — no change needed there.
    - GMAC fail-closed gate + UART RXSTALE erratum gate extended to CR880X
      (see items 20–21 below for file locations).
14. `u-boot-2016/failsafe/modules/firmware_rt3000_b.c` —
    - `fw_pick_target()`: CR880X accepts only "rootfs" (like SINGLE).
    - `RT3_FW_MAX_PEB_COUNT`: 1024 for CR880X (932 PEBs in the rootfs extent),
      640 unchanged for H3C. Side effects: `rt3_good_blocks[]` grows (static,
      fine); `lnum_seen[]` in `fw_validate_ubi()` grows 10KiB → 16KiB of stack
      (acceptable; the failsafe has an 8MiB malloc arena).
    - `fw_layout_handler()`: CR880X advertises `write_supported:true,
      ptable_write_supported:false` (firmware writes allowed, partition-table
      writes advertised as unsupported).
    - OEM catalog refusal extended to CR880X (`oem_firmware_needs_dual_layout`):
      H3C OEM firmware was never verified on a merged rootfs.
    - OEM SHA-256 catalog left INERT (no code change): it never matches
      OpenWrt FITs (exact size+SHA-256 match required; a collision is
      cryptographically infeasible in practice).
15. `u-boot-2016/failsafe/modules/slots_rt3000_b.c` — NO change needed:
    `format_slots()`/`scan_slots()` iterate `layout->count` (1 for CR880X) and
    use `mode_name()` ("cr880x").
16. `u-boot-2016/failsafe/modules/rt3000_b_metadata_core.c` — U-Boot install
    gate re-keyed to CR880X-only: model "Xiaomi CR880X (M79)" → board id 8,
    compatible "xiaomi,cr880x" → cb 8, machid must be 0x08040000 for board 8
    (a stray H3C U-Boot gives board 2 ≠ target 8 and is rejected, and vice
    versa). `embedded_fdt_identity()` target: CR880X → 8. `target_identity()`:
    `#elif defined(RT3_METADATA_CR880X)` branch added (via the failsafe
    Makefile `-DRT3_METADATA_CR880X` flag). The H3C-prefixed lookalike
    rejection does not trigger for "Xiaomi…" (no "H3C HW-" prefix).
17. MIBIB/ptable web writes DISABLED (four layers; MIBIB READ untouched):
    a. `failsafe/modules/metadata_rt3000_b.c` `rt3_metadata_validate_target()`:
       CR880X + kind MIBIB → `-EPERM` before any staging (choke point: no
       token is minted, so no MIBIB write can be committed).
    b. `failsafe/modules/upgrade.c` `metadata_kind_for_upgrade()` is
       B/A/C/D-gated and compiled OUT for CR880X — the legacy /upload path
       cannot reach a metadata MIBIB write.
    c. `board/qca/arm/common/failsafe.c` `failsafe_write_image()`: CR880X
       returns `-EROFS` ("read_only_stage0") like the B stage0 — the legacy
       /upload direct-write path (hardcoded `flash 0:HLOS` / `flash rootfs` /
       `flash 0:MIBIB` command lists, no layout-module check) is closed for
       CR880X. All writes go through the layout-validated paths (/firmware/*
       for firmware, metadata for uboot/art/cdt). Initramfs RAM boot does NOT
       call this function (it returns success without writing), so the
       first-test vehicle is unaffected.
    d. `fw_layout_handler()` advertises `ptable_write_supported:false` (item 14).
    Note: static web pages mentioning ptable may still render, but backend
    writes are rejected at every layer — backend enforcement is what matters.
18. `u-boot-2016/release-tools/appsbl_packager.py` — `--board` choices extended
    with "X" (load address 0x4A920000 and partition size 0x140000 unchanged).
19. NAND — NO code changes (both task steps conditional, conditions false):
    - QPIC descriptor for F50D1G41LB ALREADY EXISTS in
      `drivers/mtd/nand/qpic_nand.c` (id {0xc8,0x11}, page 2048, erase
      0x20000, 64 pgs/blk, 1024 blocks, spare 64, density 0x08000000,
      num_bits_ecc_correctability 4).
    - Catalog row `h3c-oem-c811-128m-2k-sp64` ALREADY EXISTS in
      `include/h3c_nand_catalog.h` (F50D1G41LB, {0xc8,0x11}, 128MiB, 2048, 64,
      131072, spare 64, ECC masks MODE4, capabilities 0x3f).
    - ID unique → NO profile pin at build (built WITHOUT the four H3C_NAND_*
      env vars; the script requires all four together or none).
    - ECC: H3C evidence is ECC4 (chip minimum); Xiaomi stock chain is ECC8
      (kuncy7 comment); the kernel runs ECC4. The ported U-Boot's ECC compat
      layer (H3C_NAND_ECC_COMPAT, default y via COMMON && !NOR_RESCUE) samples
      the existing format at runtime (ENV CRC + UBI metadata) and preserves
      the proven mode — the first boot answers it; failure mode is fail-closed
      to recovery, not a brick.
    - `h3c_normalize_nand_bootargs()` is runtime-detected
      (h3c_nand_ecc_io_mode) — safe for CR880X, no change.
20. `u-boot-2016/drivers/net/ipq5018/ipq5018_gmac.c` — added CR880X to the
    MAC-read fail-closed gate (a MAC read failure now fails the boot instead
    of continuing with a garbage MAC).
21. `u-boot-2016/drivers/serial/qca_uart.c` — added CR880X to the RXSTALE
    receiver-recovery workaround gate (same UART IP erratum, prism CR/548280;
    the trigger is itself an error state).
22. Deliberately NOT changed:
    - `lib/Makefile` rt3000_b_bootargs.o stays B-only (B-block composer;
      CR880X uses the fallback path).
    - `drivers/mtd/nand/qpic_nand.c` QPIC_STAGE0_UNUSED / include gates:
      DUAL_ECC is defined for CR880X (via ECC_COMPAT), so the model-info
      function exists and the helpers are `__maybe_unused` — no change needed.
    - `include/configs/ipq5018.h` DUALSLOT_PORT: defined but NEVER USED
      anywhere in the tree (dead symbol) — leaving it undefined for CR880X
      has zero effect.
    - `lib/h3c_nand_ecc.c` board role: CR880X returns UNKNOWN (no new role
      added). Consequence: APPSBL (U-Boot) installs via the ported web UI are
      REFUSED by the ECC/SBL1 gate in the first build — a safe default (the
      first flash uses SSH/trigsoft, not the ported UI; later U-Boot updates
      can revisit the SBL1 check once the SBL1 format is proven). Firmware
      writes are unaffected (they do not require a known board role).
    - `include/net/httpd_upload_limits.h`: CR880X falls to the `#else` branch
      (firmware URIs /firmware/layout, /firmware/validate, /firmware/write are
      NOT /upload → allowed up to the 80MiB cap; the 1.25MiB metadata cap
      applies only to the literal /upload URI). Firmware upload (20MiB)
      works; the legacy /upload path is read-only for CR880X anyway (item 17c).

23. Build-iteration fixes (found by the build itself, not in the original
    plan — see §3 for the attempt log):
    a. `u-boot-2016/arch/arm/dts/ipq5018-cr880x.dts` (AND the
       `cr880x-board/` skeleton, kept in sync): reworded all comments to
       avoid the literal string "machid" — the Makefile.lib DTB-table
       extractor greps the DTS text for "machid" and comment matches
       corrupted the table. Only `machid = <0x08040000>;` matches now.
       The skeleton-vs-build DTS diff is now ONLY the 2-line header status
       (skeleton still says Q1 PLACEHOLDER / Q3 PARTIAL; build copy says
       Q1/Q2/Q3/Q6 RESOLVED).
    b. `u-boot-2016/board/qca/arm/common/failsafe.c`: the legacy write
       functions (failsafe_write_firmware/uboot/art/cdt/ptable/simg) and
       their helpers (print_upgrade_hint, make_gpt_write_cmd,
       get_nand_writable_data_size, failsafe_run_command_list,
       failsafe_run_command_capture, _add_cmd_to_list,
       handle_command_too_long, handle_too_many_commands,
       handle_run_command_failed, failsafe_run_command) are excluded for
       CR880X with the same B-style guards (they are dead code once the
       -EROFS branch is taken; -Werror=unused-function would otherwise fail
       the build). Helpers that ARE used elsewhere were left alone.
    c. `u-boot-2016/drivers/mtd/nand/qpic_nand.c`: added CR880X to the
       `qpic_nand_model.h` include gate (the DUAL_ECC model-info function
       needs the struct), to the QPIC write-window production region gate
       (rt3_fw_write_window_open/close, rt3_named_nand_write_window_open —
       the firmware-write path needs the REAL checked windows, not the
       -EROFS stubs), and to the fw_write/fw_core/layout/smem include gates.
    d. `u-boot-2016/failsafe/modules/env.c`: CR880X gets the full B-style
       env web UI — gates 26 (search.h), 37 (append_entry), 184 (RAM read
       path), 234 (persistent mutation), 513 (info handler), 568/607/684/
       732/763/836 (list/set/unset/reset/restore handler bodies), 903
       (registration), plus negative generic-fallback gates 134, 596, 674,
       752, 817 (positive and negative gates must move together). The env
       persistent target is 0:APPSBLENV (same 512 KiB partition on CR880X);
       protected names (bootcmd, bootargs, bootdelay, ethact, mtdparts,
       mtdids) are generic. Left alone: gate 23 was considered and then
       correctly added after all (see e) — and gates 84/119 (form-value
       strictness variants; the generic branches work for CR880X).
    e. `u-boot-2016/failsafe/modules/env.c` gate 23 (`rt3000_b_env.h`) and
       `u-boot-2016/common/env_nand.c` gates 26/143/179/201/391: CR880X gets
       the B-style NAND env implementation (rt3_env_target,
       rt3_nand_env_tail_matches for the APPSBLENV protected-tail check on
       restore) and skips the generic implementation (no duplicate symbols).

## 6. Build-time verification — ALL PASSED

- [x] Script's post-olddefconfig assertions (target, COMMON, RELEASE, DTB
      name, DTS Makefile entry) — passed (build proceeded past olddefconfig
      to full compilation); `build.config` confirms CR880X=y, COMMON=y,
      RELEASE_SYSTEM_DEFAULT=y, DEFAULT_DEVICE_TREE="ipq5018-cr880x".
- [x] Script's DTB-table validation — passed (exit 0). Independently
      confirmed on `dtb_combined.bin`: table count = 1, machid = 0x08040000
      (= script letter X machid); packed DTB magic = 0xD00DFEED.
- [x] nm symbol check finds all five h3c_boot_* symbols (T):
      h3c_release_autoboot, h3c_boot_recovery, h3c_boot_decide,
      h3c_boot_sample_reset, h3c_boot_load_failed.
- [x] ELF: stripped ARM ELF32 EXEC, entry = 0x4A920000, exactly one LOAD
      (0x4a920000, size 0x96498 → ends 0x4a9b6498 < 0x4AA00000) + one
      GNU_STACK, no BSS-backed content (packager enforced).
- [x] Outputs appsbl.mbn (627,864 B) + appsbl.partition.bin (exactly
      0x140000 B, 0xFF-padded, head == MBN), SHA256SUMS matches independent
      hashes, provenance.json (board X, hardware_validation NOT_EXECUTED,
      installation_status "offline candidate only").
- [x] Linked ELF's DTB matches intended CR880x values (decompiled
      `ipq5018-cr880x.packed.dtb`): host_name "CR880X", model "Xiaomi
      CR880X (M79)", compatible "xiaomi,cr880x", machid 0x08040000,
      config_name "config@mp02.1", keys reset 25 (0x19) / wps 23 (0x17),
      LEDs sys-blue 19 (0x13) / sys-yellow 17 (0x11) / net-blue 22 (0x16) /
      net-yellow 20 (0x14), MDIO 36/37 (0x24/0x25), GMAC1 unit 0 base
      0x39C00000, GMAC2 unit 1 base 0x39D00000, switch_gpio 26 (0x1a),
      switch_port_count 4, switch_phy_address <0 1 2 3>, mac_pwr TODO
      (0xaa545, driver default, as planned).
- [x] Link-map text base 0x4A920000 (u-boot.map: "Address of section .text
      set to 0x4a920000").
- [x] Rescue LAN mapping in the built config: failsafe code sets
      ethact=eth1 + ethprime=eth1 (failsafe.c); eth1 = GMAC1 (unit 1,
      0x39D00000, SGMII) → QCA8337 CPU port 6 → LAN ports 1–3; ELF strings
      confirm ipaddr=192.168.10.1, serverip=192.168.10.2; rescue PC must
      plug into a LAN port, not WAN. ELF strings also confirm the CR880X
      bootargs (`ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs`)
      and console (`bootargs=console=ttyMSM0,115200n8`).

## 7. Outputs

- `build-out-cr880x-14/appsbl.mbn` — 627,864 bytes, sha256
  `ee54e6f0ba26ed5cf8679d97b7d3563d64e8e117a9421b523c29418b3b1cb104`.
- `build-out-cr880x-14/appsbl.partition.bin` — 1,310,720 bytes (0x140000),
  sha256 `7049218aea11a7874443e61099266d131accb761bcb2d77161aa18a96fa44771`.
- `build-out-cr880x-14/h3c-hw-x-common-release.elf` (6,458,376 B),
  `.strip.elf` (616,712 B), `ipq5018-cr880x.packed.dtb` (1,421 B),
  `dtb_combined.bin` (4,976 B), `build.config`, `toolchain.txt`,
  `provenance.json`, `SHA256SUMS`.
- Full build log: `build-cr880x-14.log` (success); attempts 1–13 in
  `build-cr880x-1.log` … `build-cr880x-13.log`.

## 8. Remaining risks — READ BEFORE ANY FLASH (unchanged by this build)

- **One-slot fallback is UNVERIFIED.** If the ported U-Boot is bad and the SBL
  does not fall back to the other APPSBL slot, that is a dead-U-Boot brick
  requiring programmer/EDL. The one-slot plan reduces but does not eliminate
  risk. Flash only one slot, read back and hash BEFORE reboot, never write
  both slots in the first attempt.
- **AArch64 monitor handoff is unprovable from source.** The handoff code is
  compiled in (`Jumping to AARCH64 kernel via monitor`), but the only runtime
  condition (`is_scm_armv8()`, a property of the device's SBL/TZ) cannot be
  proven without booting. RAM initramfs test FIRST (rescue-page initramfs
  upload in the ported U-Boot, writes nothing to flash; Build #6 initramfs.itb
  19,347,884 B fits the 32MiB limit).
- **Telnet does not exist on trigsoft** (user-confirmed). Serial requires
  opening the case, which the user declines. The ported U-Boot's own webterm
  is the console path after a successful flash.
- **SMEM attr pattern** (see §5 item 12 note) and **ECC mode** (see §5 item 19)
  are first-boot unknowns with fail-closed behavior.
- This build has NOT been flashed, NOT been booted, and does NOT prove the
  64-bit kernel runs on this device. The 64-bit handoff on the trigsoft chain
  was separately proven by the user's ImmortalWrt 24.10 boot (2026-11-03), but
  that says nothing about THIS U-Boot binary.
