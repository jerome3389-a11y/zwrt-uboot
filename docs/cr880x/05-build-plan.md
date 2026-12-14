# CR880x web U-Boot port — build plan, risks, one-slot-first flash safety plan

**Scope of this plan:** everything up to and including the first flash
of the ported U-Boot. No step here has been executed; the board files
in `cr880x-board/` are skeletons, not build inputs. Do not flash
anything until every "must resolve first" item below is closed.

## Phase 0 — Resolve the open questions first (no code until these land)

| # | Question | How to answer (no router contact needed for most) |
|---|---|---|
| Q1 | CR880x SBL machid (SMEM 425/137) | From the stock CR880x SBL's behavior: check hzyitc's ax3000 DTS / docs for the machid the stock chain reports; if the trigsoft U-Boot's `bdinfo` output is ever obtainable (TTL/webterm), read `arch_number` directly. Single-DTB fallback softens a mismatch, but `build-release.sh`'s DTB extraction requires the table machid to equal the script's letter machid. |
| Q2 | CR880x GPIOs (RESET, WPS, LEDs, switch ports/PHYs, UART, QSPI, MDIO, switch-reset) | hzyitc's ax3000 DTS (`ipq5000-ax3000.dts`) first — same IPQ5000 + QCA8337 family; hardware probing (multimeter/continuity, board photos) second. H3C values (34/38/24/23) are candidates, not facts. |
| Q3 | CR880x NAND chip (JEDEC ID, QPIC model string, spare 64 vs 128, stock-chain APPSBL ECC) | Running system's `dmesg` NAND probe lines (no hardware probing needed); or U-Boot `nand info` if a console is ever available. No catalog row can be written until Q3 is answered, and the chip must also exist in the QPIC descriptor table. |
| Q4 | Confirm new identifiers | Target `CONFIG_TARGET_IPQ5018_CR880X`, defconfig `ipq5018_cr880x_defconfig`, DTS `ipq5018-cr880x.dts`, build letter (suggested `X`), localversion `-cr880x1`, prompt `CR880X# `. Confirm before writing code. |
| Q5 | CR880x SMEM `rootfs` extent offset | Read from the running device's SMEM table (via SSH: the kernel's partition view / `/proc/mtd` gives the merged extent size 116.5 MiB; the flash offset must be confirmed from the SMEM table itself or from the bootloader's view). The slot resolver reads it at runtime; Q5 is needed to sanity-check the first build, not to hardcode it. |
| Q6 | CR880x QCA8337 port mapping (WAN vs LAN, populated PHYs) | hzyitc ax3000 DTS switch config first; wiring verification second. Determines `switch_port_count` / `switch_phy_address` and the rescue LAN's `eth1` mapping. |

## Phase 1 — Board files (in the port repo, a fork/copy of H3C-NX30-Uboot)

Ordered steps (file-by-file detail in `02-port-map.md`):

1. `build-release.sh`: add the board-letter case (name/config/target/
   machid) + extend the D-board `nm` symbol check to the new letter.
2. `u-boot-2016/configs/ipq5018_cr880x_defconfig`: from the skeleton
   in `cr880x-board/` (HW-B base + D cherry-picks SHA1/CMD_HASH/
   CMD_NAND/CMD_PING). Verify no symbol appears twice with conflicting
   values.
3. `u-boot-2016/board/ipq5018/Kconfig`: new target in the choice
   (`select H3C_DEFAULT_WEB`); add to `H3C_IPQ5018_COMMON` default-y
   and `H3C_RELEASE_SYSTEM_DEFAULT` depends.
4. `u-boot-2016/arch/arm/dts/ipq5018-cr880x.dts`: from the skeleton in
   `cr880x-board/` with all TODOs resolved (Q1/Q2/Q6). Keep
   `config_name = "config@mp02.1", "config-mp02.1"`.
5. `u-boot-2016/arch/arm/dts/Makefile`: add the `dtb-$(CONFIG_TARGET_IPQ5018_CR880X)`
   line.
6. `u-boot-2016/include/h3c_board_profile.h`: CR880x label/family
   branch; split `H3C_RESET_GPIO` / `H3C_WPS_GPIO` per-target if GPIOs
   differ from 34/38.
7. `u-boot-2016/include/h3c_boot_policy.h`: add `H3C_BOOT_CR880X`.
8. `u-boot-2016/lib/h3c_boot_policy.c`: `release_board()` branch
   **before** the `#else → D` fallthrough (critical — without it the
   CR880x build silently inherits D's reset GPIO).
9. `u-boot-2016/lib/h3c_boot_policy_core.c`: CR880x reset-GPIO case.
10. `u-boot-2016/failsafe/modules/Makefile`: extend the B/D gates to
    the new target (buttons, boot_default, mac; firmware/metadata/
    slots are COMMON-gated, automatic).

## Phase 2 — Layout, gates, NAND (the port's real code changes)

11. **Layout generalization (largest change):**
    `lib/rt3000_b_layout.c` + `include/rt3000_b_layout.h` — add a
    CR880x layout mode accepting one 116.5 MiB `rootfs` extent at the
    CR880x SMEM offset; keep the refuse-anything-else posture
    (name + geometry: 2048-byte page, 128 KiB PEB, PEB-aligned
    offset/size). Apply consistently in the boot-slot resolver, the
    firmware-write path, and the slots page.
12. **Slot resolver:** `board/qca/arm/common/cmd_bootqca.c` — route
    the CR880x target through the generalized single-layout path
    (RT3000_B-style prepare function, extended to the CR880x symbol).
    Keep verbatim: the NAND branch of `do_boot_unsignedimg()` (mtdids /
    mtdparts → `ubi part fs` → `ubi read 0x44000000 kernel` →
    `config_select()` → `bootm 0x44000000#config`),
    `CONFIG_DISABLE_SIGNED_BOOT` set, `CONFIG_DISABLE_KERNEL64`
    **unset**. Keep the release policy (RESET → recovery, failure →
    recovery, 3 s UART break, recovery LAN 192.168.10.1).
13. **Firmware-write path:**
    `failsafe/modules/firmware_rt3000_b.c` — accept the CR880x layout
    in `fw_target_geometry()` + write-time re-validation; drop or leave
    inert the H3C OEM SHA-256 catalog (it does not block OpenWrt FIT
    firmware, but it is H3C-only).
14. **U-Boot install gate:**
    `failsafe/modules/rt3000_b_metadata_core.c` — re-key `fdt_board()`
    to a CR880x board-name/machid allowlist (so a stray H3C image
    cannot be flashed to a CR880x). Keep the ELF→MBN-v3 container
    rules (entry/load `0x4a920000`, one file-backed LOAD,
    `0x140000` partition — SoC-family facts, not H3C-brand facts).
15. **MIBIB writes off:** `failsafe/modules/metadata_rt3000_b.c` +
    `upgrade.c` — remove the MIBIB write kind and the
    `ptable_write_supported` advertisement; keep MIBIB read-only.
    (Merged-layout decision: see `04-merged-layout-decision.md`.)
16. **NAND profile:** `include/h3c_nand_catalog.h` — append one CR880x
    row once Q3 is answered (profile_id
    `h3c-oem-<idhex>-128m-2k-sp<64|128>`, 134217728/2048/64/131072,
    spare, ECC/source masks, `qpic_mtd_oob_ecc4/8` 64/0 or 64/80,
    capabilities `0x3f`); `drivers/mtd/nand/qpic_nand.c` — add a QPIC
    descriptor entry **only if** the chip is absent from
    `qpic_serial_nand_params`.
17. **Packager:** `release-tools/appsbl_packager.py` — extend `--board`
    choices with the new letter (only if a new letter is used). No
    change to load address / partition size.

## Phase 3 — Toolchain and build

18. **Toolchain:** obtain OpenWrt **GCC 8.4.0 (r16847-f8282da11e) +
    binutils 2.34**, target `arm_cortex-a7+neon-vfpv4`, musl EABI,
    OpenWrt 21.02 SDK, independently (BUILDING.md provides **no
    verified download URL**). Do NOT use GCC 5.2.0 / binutils 2.24
    (pre.1 combo) and do NOT use the clone's `staging_dir/` toolchain
    (that is the pre.1 toolchain). Host tools: `make`, `python3`,
    `sha256sum`, plus libbsd for `strlcpy`/`strlcat` host tools.
    Set `KCFLAGS="-ffile-prefix-map=$PWD/=/build/"` for reproducible
    builds. (Byte-identity with H3C's published candidates does not
    matter for CR880x — different board — but a working, reproducible
    build does.)
19. **Build:** `CROSS_COMPILE=<prefix> ./build-release.sh X <new-absolute-out-dir>`
    (+ the four NAND env vars if a profile is pinned:
    `H3C_NAND_PROFILE_ID`, `H3C_NAND_SOURCE_MASK`,
    `H3C_NAND_LOAD_ECC_BITS`, `H3C_NAND_STORAGE_ECC_BITS`, all four
    together or none). The script forces
    `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y` — never build the release
    image with a raw `make` (it would sit in the web UI at every
    power-on).
20. **Build-time verification (all must pass before any flash):**
    - Post-`olddefconfig` assertions pass (target, COMMON, RELEASE,
      DTB name, DTS Makefile entry).
    - `nm` symbol check finds the five `h3c_boot_*` symbols.
    - DTB extraction validates: exactly one table entry, entry machid
      == script machid, FDT magic `0xD00DFEED`.
    - ELF: stripped ARM ELF32, entry == `0x4A920000`, exactly one LOAD
      + one GNU_STACK header, LOAD below `0x4AA00000`, no BSS-backed
      content (the packager enforces these and rejects, never
      truncates).
    - Outputs: `appsbl.mbn` + `appsbl.partition.bin` (exactly
      `0x140000` bytes, `0xff`-padded), `SHA256SUMS`, `provenance.json`.
    - **Pre-flash checks (no hardware):** confirm the linked ELF's
      DTB (machid, `config_name`, GPIO values) matches the intended
      CR880x values; confirm the link map's text base is `0x4A920000`
      (expected — confirm, don't assume); confirm the MBN size fits
      the `0x140000` partition.

## Phase 4 — First flash: ONE SLOT ONLY (safety plan)

**Principle:** flash the ported U-Boot to **only ONE APPSBL slot**
first, keep trigsoft in the other slot as fallback. The ported U-Boot
is unverified on CR880x hardware until it boots once; the one-slot
plan bounds the damage of a bad first build to (at worst) a
fallback-dependent recovery, not a guaranteed brick.

Steps, in order:

1. **Backup before anything (from SSH on the running HZYITC 5.4):**
   dump mtd11 (`0:APPSBL`) and mtd12 (`0:APPSBL_1`) — the known-good
   trigsoft images — plus mtd13 (`0:ART`, caldata) and the full
   `/proc/mtd` map, and store them off-device. Also record the current
   BOOTCONFIG selector value (which APPSBL slot the SBL boots by
   default). Without these backups, no flash step is authorized.
2. **Choose the target slot:** flash the ported image to the
   **non-default** APPSBL slot if the SBL's slot selection allows
   choosing it (i.e. if BOOTCONFIG can select the other slot, or if
   the SBL tries slots in a known order). If the slot-selection
   mechanism is unknown, flash mtd11 only (one slot) and keep mtd12
   untouched — never write both slots in the first attempt.
3. **Write method:** from SSH (`mtd write` to the single chosen
   `/dev/mtd11` or `/dev/mtd12` device) or from the existing trigsoft
   web UI **only if** it targets one slot (trigsoft's web UI is
   minimal — one firmware upload, automatic mode; whether its U-Boot
   update, if any, targets one or both APPSBL slots is **unknown** —
   do not use it for the first flash unless that is established).
   Verify the write by reading back the slot and comparing hashes
   before rebooting.
4. **Reboot and observe:** if the new U-Boot boots, its web UI should
   appear at 192.168.10.1 (reset-held boot if the release policy
   routes there, or normal boot → rescue page on the 3 s window).
   Confirm: the web UI shows CR880x labels (not H3C), the slots page
   shows the single merged `rootfs` extent, and the backup endpoint
   can read back both APPSBL slots.
5. **If the new U-Boot does not boot:** the fallback depends on the
   SBL's slot behavior (see Risks — this is the residual risk). Do
   **not** write the second slot with the same image ("maybe the
   other slot will work" is not a recovery plan). Reassess from the
   symptom: no output at all → suspect NAND profile/ECC or text-base
   problem; web UI up but boot refuses → suspect layout-mode or
   ECC-compat gate problem (fail-closed → recovery, the safe failure
   mode); hang at the handoff line → suspect the SBL/TZ monitor probe
   (kernel-side, not U-Boot-side — the U-Boot itself is fine and the
   rescue page remains reachable by reset-held boot).
6. **Only after the ported U-Boot is proven on one slot** (web UI up,
   layout accepted, backup works) may the second slot be considered —
   and only as a deliberate second step, not as part of the first
   flash.

## Phase 5 — First kernel boot (after the U-Boot is proven)

7. **RAM-boot the 6.18 initramfs FIT first** (zero flash writes): via
   the rescue page's initramfs upload (≤ 32 MiB; Build #6
   `initramfs.itb` is 19,347,884 B — fits) or via
   `tftpboot 0x44000000 initramfs.itb` +
   `bootm 0x44000000#config@mp02.1` from the U-Boot CLI/webterm.
   This proves the monitor handoff on the CR880x SBL/TZ (Q4). Verify
   the log reaches `Jumping to AARCH64 kernel via monitor` and the
   kernel starts. If it hangs there, the U-Boot itself is still fine
   (reset-held boot → rescue page) — the failure is the monitor
   probe, and it is a U-Boot-replacement-level problem, not a
   firmware-side fix.
8. Only then, flash a UBI image into the merged `rootfs` extent's
   volumes — growing `kernel`/`rootfs` volumes as needed (existing
   3.3/7.1 MiB volumes are too small for the 6.18 image; use the
   initramfs whole-disk `ubiformat` route or the SSH resize dance —
   see `04-merged-layout-decision.md`).
9. Boot from flash with the merged-layout bootcmd
   (`04-merged-layout-decision.md`), and verify `root=/dev/ubiblock0_1`
   against the 6.18 FIT's `append-bootargs` (they must agree, not stack).

## Risks (with mitigations and residual risk stated honestly)

| Risk | Consequence | Mitigation | Residual risk |
|---|---|---|---|
| Wrong RESET GPIO | Cannot enter web recovery by button; release policy may route wrongly | Verify from hzyitc DTS + hardware before building; keep TTL as backup if available | Medium until Q2 closes — recovery entry is the safety net, so a wrong reset GPIO degrades every later step |
| Wrong LED GPIO | No LED feedback (cosmetic) | Verify with Q2; LED failure does not block boot or recovery | Low (cosmetic only) |
| Wrong NAND profile / ECC | SBL cannot load the new APPSBL (no web UI at all) **or** U-Boot cannot read NAND (no boot) | Match profile to the fitted chip + stock-chain ECC (Q3); build with the four NAND env vars; verify chip ID first | **High until Q3 closes — this is the brick risk.** No ECC conversion exists anywhere; a wrong ECC profile is not recoverable from software |
| Wrong machid | DTB table mismatch | Single-DTB fallback (build still boots its one DTB); build-time DTB extraction catches a script/table mismatch early | Low (build-time catch, not a brick) |
| Layout-mode bug | Boot refuses, device stays in recovery | Fail-closed design (refuse → web recovery, not a boot loop); the layout mode is the most-reviewed change | Low (safe failure mode) — but it blocks all kernel boots until fixed |
| Monitor handoff fails on CR880x SBL/TZ | Hang at `Jumping to AARCH64 kernel via monitor` / `Can't boot kernel` | RAM initramfs test first (zero flash writes); the U-Boot itself stays intact and the rescue page remains reachable by reset-held boot | Low probability (IPQ5000 + QSDK-era TZ, same family as H3C HW-B/D), but **unprovable from source** — only a real boot test closes it |
| One-slot fallback unverified | If the new U-Boot is bad **and** the SBL does not fall back to the other APPSBL slot, the device has no working U-Boot | One-slot-first plan (never write both slots in the first attempt); full backups of both slots + ART before flashing | **Residual: a dead-U-Boot brick requiring programmer/EDL recovery.** The one-slot plan reduces risk but does not eliminate it, because the SBL's fallback behavior on this board is unverified. State this to the user before any flash, not after |
| H3C web-UI write paths untested on CR880x geometry | Firmware/U-Boot writes could misbehave on the 116.5 MiB extent | Generalize the layout mode in all three places (boot, write, slots page); test the write path with a known image first (e.g. re-flash the known-good HZYITC 5.4 UBI via the new web UI) before trusting it with the 6.18 image | Medium until the write path is proven on hardware |
| Toolchain availability | No verified download URL for GCC 8.4.0 / 21.02 SDK in the repo | Obtain independently and verify; a different toolchain still builds a working U-Boot (byte-identity with H3C candidates is not required for CR880x) | Low (build problem, not a device problem) |
| RAM-rescue testing unavailable | Cannot test the ported U-Boot without flashing it | The RAM-rescue ELF (`0x49A20000`) is loaded by an installed U-Boot via `bootelf` — trigsoft's minimal web U-Boot likely lacks `bootelf` and has no CLI access without TTL, so RAM-rescue testing is probably unavailable | Accepted: the first test **is** a one-slot flash (see Phase 4) |
| FIT hash verification (SHA-1) | B-pure build risks failing FIT hash verification on the sha1 node | Cherry-pick `CONFIG_SHA1=y` (+ `CONFIG_CMD_HASH=y`) from HW-D into the CR880x defconfig | Low (closed by the defconfig change, verified at first FIT boot) |
| `boot_from_mem()` bare `bootm` (no `#config` suffix) | On a multi-config FIT, the default/first config may not be `config@mp02.1` | Keep the FIT single-config (already the case for Build #6); optionally patch `boot_from_mem()` to append `#config@mp02.1` | Low (single-config FIT is unambiguous) |
| Recovery LAN port mapping | Rescue page unreachable on the wrong LAN port | Re-verify the CR880x switch wiring (Q6) and the `eth1` mapping before relying on 192.168.10.1 | Medium until Q6 closes |
