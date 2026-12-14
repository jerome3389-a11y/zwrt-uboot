# CR880x web U-Boot port — boot-compatibility check

Question: does H3C's bootcmd handle (a) FIT images and (b) the
AArch64-via-monitor handoff, as needed by the target kernel — aarch64
OpenWrt 6.18 FIT, single config `config@mp02.1`, load `0x41000000`, gzip,
crc32+sha1 hashes, no signatures?

**Verdict: YES, with conditions (all verified from source).** The H3C
build is a 32-bit U-Boot that boots 64-bit kernels through the TrustZone
monitor — the same mechanism that boots H3C's own aarch64 QSDK kernels.
The remaining runtime condition (the device's SBL/TZ answering the
ARMv8-32 SCM probe) is a property of the CR880x's existing SBL/TZ, not
of the U-Boot build, and can only be confirmed by a real boot test
(RAM initramfs first — zero flash writes).

## 1. The boot command and the effective production flow

Compile-time default (`u-boot-2016/include/configs/ipq5018.h`, verified):

```c
#define CONFIG_BOOTCOMMAND "bootipq"
#define CONFIG_BOOTARGS "console=ttyMSM0,115200n8"
#define QCA_ROOT_FS_PART_NAME "rootfs"
#define CONFIG_BOOTDELAY 3
```

But for a **release build** (what `build-release.sh` produces, which
forces `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y`), the stored bootcmd is
**never run**. `common/autoboot.c` `autoboot_command()` (verified):

```c
/* Dedicated release path ignores all imported command strings */
if (abortboot(3)) return;
h3c_release_autoboot();
return;
```

`lib/h3c_boot_policy.c` `h3c_release_autoboot()` (verified logic):
if `h3c_boot_decide()` == `H3C_BOOT_SELECTED` → `run_command("bootipq",
0)`; if `h3c_boot_load_failed(result)` → `h3c_boot_recovery()` (→
`httpd` on `eth1` 192.168.10.1); else → `h3c_boot_recovery()`.
`h3c_boot_decide()` (verified): web recovery unless `release_system &&
format_ready && reset == RELEASED`.

Effective production flow (verified):

```
power-on → board_init / SMEM read (flash type, partition table, BOOTCONFIG)
  → main_loop(): do_network_check() + do_httpd_check()
      (RESET held 3 s / 9008 mode / failsafe env → httpd 192.168.10.1, cli_loop())
  → autoboot_command(): abortboot(3) window (UART key → CLI)
  → h3c_release_autoboot(): RESET held / NAND format unconfirmed → httpd recovery
      otherwise run_command("bootipq") [no arguments]
      → on failure → httpd recovery
```

For non-release builds (plain defconfig), `autoboot_command()` falls
through to the stored bootcmd (`bootipq`) after the same
`do_httpd_check()`, and `do_bootipq()` itself falls back to `httpd` on
failure. **There is no automatic fallback to the other slot on a failed
boot in the HW-B code path** — a failed CR880x boot lands in the rescue
page, not in a boot loop. Desirable for the port.

**Port pitfall (verified):** the plain HW-B defconfig selects
`H3C_DEFAULT_WEB`, and the `CONFIG_H3C_DEFAULT_WEB` branch of
`autoboot_command()` sets `s = "httpd"` unconditionally — a CR880x build
from the defconfig alone, without `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y`,
would sit in the web UI at every power-on and never boot normally.
Always build via `build-release.sh`.

## 2. `bootipq` internals (`board/qca/arm/common/cmd_bootqca.c`, verified)

`do_bootipq()` (lines ~1614–1710), HW-B/HW-D production variant, in
order:

1. **NAND/ECC gate** (H3C_NAND_ECC_COMPAT builds): if
   `!h3c_nand_ecc_ready()` → `"H3C NAND: format unknown or conflicting;
   refuse kernel boot"`, `CMD_RET_FAILURE`. (Port: re-derive the NAND
   profile for the CR880x chip — see `01-porting-analysis.md` §8.)
2. **Slot selection — RAM-only, never writes BOOTCONFIG or ENV:**
   `rt3000b_prepare_boot_slot(argc, argv)`; on error → `goto boot_done`.
3. **Cap FDT relocation:** `setenv fdt_high` + `CONFIG_IPQ_FDT_HIGH`
   (`0x4A400000`).
4. **Signed-boot is compiled OUT:** `CONFIG_DISABLE_SIGNED_BOOT` is
   defined unconditionally at `include/configs/ipq5018.h:543`, so no SCM
   kernel authentication happens on the H3C production path — the
   unsigned FIT path below is the only one that runs. (This is why an
   unsigned OpenWrt FIT can boot at all.) `do_boot_unsignedimg()` is
   always taken; `do_boot_signedimg()` is dead code on H3C builds.
5. **On failure:** release builds → `h3c_boot_load_failed(ret)` →
   `"bootipq failed, enter release web recovery"` →
   `h3c_boot_recovery()`; non-release builds → `"bootipq failed, enter
   web failsafe mode"` → `run_command("httpd", 0); cli_loop()`.

### 2.1 Slot selection (`rt3000b_prepare_boot_slot()`, lines ~89–160)

Compiled only under `CONFIG_TARGET_IPQ5018_H3C_RT3000_B` (plus A/C
production and RAM variants) — **HW-D production is NOT in that list**,
so D's slot logic is a different (storage-port) path. The CR880x
defconfig must enable the code path that handles SINGLE layout — i.e.
the RT3000_B-style prepare function, extended to the CR880x symbol
(second independent reason to base the port on HW-B).

Verified logic:

```c
/* argc must be 1 or 2 */
flash type must be SMEM_BOOT_NAND_FLASH or SMEM_BOOT_QSPI_NAND_FLASH
    /* "partition selection requires NAND boot" — CR880x SPI NAND should
       present as QSPI NAND; to be confirmed at bring-up */
rt3_layout_read(&layout);
if (ret || layout.mode == RT3_LAYOUT_UNSUPPORTED)
    /* "refusing unsupported SMEM layout" */ CMD_RET_FAILURE;
if (argc == 2) target = argv[1];                 /* "bootipq rootfs" / "bootipq rootfs_1" */
else if (layout.mode == RT3_LAYOUT_SINGLE) target = "rootfs";
else /* dual */ selector = get_bootconfig("rootfs") + rt3_layout_default_target();
if (argc == 2 || layout.mode == RT3_LAYOUT_SINGLE)
    rt3_layout_find(&layout, target, &part);
else error "boot target must be rootfs or rootfs_1 in this layout";
sfi->rootfs.offset = part->offset; sfi->rootfs.size = part->size;
bootargs = (part->name == "rootfs") ? RT3000B_ROOTFS_BOOTARGS : RT3000B_ROOTFS1_BOOTARGS;
    /* RT3000B_ROOTFS_BOOTARGS = "ubi.mtd=rootfs root=mtd:ubi_rootfs rootfstype=squashfs" */
setenv("fsbootargs", bootargs);
print "RAM-only boot %s, table row %u, rootfs 0x%llx+0x%llx"
```

Key points (verified): dual-slot vs merged differs only in this
function — dual: the BOOTCONFIG `rootfs` selector (0/1) picks which
40 MiB physical extent becomes `sfi->rootfs`; the Linux-visible name is
always `rootfs` (`qca_smem_part_to_mtdparts` renames the booted extent).
Single/merged: the argument is ignored and the one extent is used. In
both cases selection is RAM-only — `bootipq rootfs_1` boots the other
slot once without changing the persistent default; the web UI's
`/boot/default` endpoint is what persists a default change (via
BOOTCONFIG rewrite). **The kernel is NOT located by raw NAND offset and
NOT by an MTD partition name passed to Linux. It is located as a UBI
volume** (next section).

### 2.2 Unsigned kernel load (`do_boot_unsignedimg()`, NAND branch, verified)

With `sfi->rootfs.offset/size` from above, it builds and runs:

```
setenv mtdids nand0=nand0
setenv mtdparts mtdparts=nand0:0x<size>@0x<offset>(fs),${msmparts}
ubi part fs
ubi read 0x44000000 kernel
```

where `0x44000000` = `CONFIG_SYS_LOAD_ADDR` (`CONFIG_SYS_SDRAM_BASE`
`0x40000000` + 64 MiB; SDRAM size `0x10000000` = 256 MiB, same as HW-B's
fitted RAM). Then `config_select()` + `boot_os()`.

### 2.3 FIT config selection (`config_select()`, verified)

An explicit `config_name` env var wins; otherwise it walks the **control
FDT's** `config_name` string list (`gd->fdt_blob`, i.e. the U-Boot DTS —
**not** the kernel FIT, **not** the machid env var) and takes the first
entry that exists in the FIT (via `fit_conf_get_node()`), then calls
`update_bootargs()` (which for HW-B composes the final bootargs from env
`bootargs` + the FIT's `append-bootargs` property + `fsbootargs` +
`h3c.boot_slot=0x… h3c.boot_size=0x…`) and returns
`"0x44000000#<config>"` for `bootm`. For HW-B/HW-D the control DTS lists
`config_name = "config@mp02.1", "config-mp02.1"`, so the default
selection is `config@mp02.1` — **the same name the CR880x FIT carries**.
Verified: **no machid involvement in FIT config selection on this
path** (the machid env override in `boot_jump_linux()` only applies to
the 32-bit kernel path).

**For the port:** the CR880x control DTS must keep
`config_name = "config@mp02.1", "config-mp02.1"` (it already matches
the target kernel FIT — a fortunate coincidence, not a reason to keep
the H3C labels). A single-config FIT removes any selection ambiguity.

## 3. FIT handling — what the code actually requires

- `CONFIG_FIT=y`, `CONFIG_FIT_VERBOSE=y`,
  `# CONFIG_FIT_SIGNATURE is not set` (unsigned FIT) — the target FIT
  has no signature nodes, so this matches.
- FIT hashes: the target FIT uses crc32+sha1. HW-B's defconfig has
  `# CONFIG_SHA1 is not set` (SHA-256 on) — **risk: failing FIT hash
  verification on the sha1 node**. HW-D has `CONFIG_SHA1=y` +
  `CONFIG_CMD_HASH=y` and covers both. The CR880x defconfig therefore
  enables `CONFIG_SHA1=y` (cherry-picked from D; see `02-port-map.md`
  item 2).
- The FIT load address `0x41000000` is distinct from the FIT staging
  address `0x44000000`, so decompression does not overwrite its own
  source. `fdt_high = 0x4A400000` caps FDT relocation below U-Boot's
  text base (`0x4A920000`); the ~27 KiB DTB fits comfortably.
- `bootm 0x44000000#config@mp02.1` (flash path) and bare
  `bootm 0x44000000` (initramfs path) both reach the same
  `boot_jump_linux()`.

## 4. AArch64 handoff — the code, quoted

The H3C build is 32-bit U-Boot (`CONFIG_CPU_V7`, `CONFIG_ARM=y`,
`CONFIG_ARCH_IPQ5018`, no `CONFIG_ARM64`). The AArch64 path lives in
the generic 32-bit ARM boot code, guarded only by
`CONFIG_DISABLE_KERNEL64`.

`arch/arm/lib/bootm.c` `boot_jump_linux()` (32-bit branch, verified):

```c
struct aarch64_hdr { ... };  /* magic "ARM\x64" (0x644d5241) at offset 0x38 */
TEST_AARCH64(ptr) = (ptr->magic == AARCH64_LINUX_MAGIC);
machid = gd->bd->bi_arch_number, overridden by env "machid" if set
    /* "Using machid 0x%lx from environment" */
r2 = ft_addr if FDT present else bi_boot_params;
#ifndef CONFIG_DISABLE_KERNEL64
if (TEST_AARCH64(((struct aarch64_hdr *)kernel_entry))) {
    jump_kernel64(kernel_entry, images->ft_addr);
} else {
    /* 32-bit kernel path (nonsec switch or kernel_entry(0, machid, r2)) */
}
```

`arch/arm/cpu/armv7/qca/common/scm.c` `jump_kernel64()` (also guarded
by `#ifndef CONFIG_DISABLE_KERNEL64`, verified):

```c
param.reg_x0 = (u32)fdt_addr;
param.kernel_start = (u32)kernel_entry;
desc.arginfo = QCA_SCM_ARGS(2, SCM_READ_OP);
desc.args[0] = (u32)&param;
desc.args[1] = sizeof(param);
if (!is_scm_armv8()) { printf("Can't boot kernel: %d\n", ret); hang(); }
printf("Jumping to AARCH64 kernel via monitor\n");
ret = scm_call_64(SCM_ARCH64_SWITCH_ID, SCM_EL1SWITCH_CMD_ID, &desc);
printf("Can't boot kernel: %d\n", ret);
hang();
```

`is_scm_armv8()` probes the monitor with an SMC32 QCA_IS_CALL_AVAIL
call; if the monitor does not answer as ARMv8-32 SCM, the boot **hangs**
with `"Can't boot kernel"` — it does not fall back to 32-bit boot.

Verified facts:

1. `CONFIG_DISABLE_KERNEL64` is **not set anywhere** in the H3C
   defconfigs, `include/configs/ipq5018.h`, or board Kconfig (grep over
   `configs/`, `include/configs/ipq5018.h`, `board/` returned nothing),
   so both `TEST_AARCH64`/`jump_kernel64` and the SCM switch call are
   compiled in. (`CONFIG_CMD_DISABLE_EXECTZT` is set, but that only
   disables the separate TZT path, not `jump_kernel64`.)
2. The trigger is purely the decompressed kernel image header: after
   `bootm`'s LOADOS stage decompresses the FIT kernel (gzip) to its FIT
   load address, `images->ep` points at that address, and
   `TEST_AARCH64` checks the `ARM\x64` magic (`0x644d5241`) at offset
   `0x38` of the AArch64 Image header. **No FIT-config name, no machid,
   and no `bootm` flag gates it.** The machid env var is read but
   **ignored** on the AArch64 branch — the monitor receives only
   `kernel_start` and the FDT address in `x0` (`param.reg_x0 =
   fdt_addr`).
3. The remaining runtime condition is `is_scm_armv8()`: the stock SBL /
   TrustZone monitor on the device must answer the ARMv8-32 SCM probe.
   This is a property of the device's existing SBL/TZ, not of the
   U-Boot build — and the CR880x port keeps the stock SBL untouched,
   exactly as the H3C port keeps the H3C OEM SBL. The H3C HW-B/HW-D
   devices demonstrably satisfy it (their QSDK 11.5 kernels are aarch64
   and boot through this same U-Boot; the project's own docs record
   HW-B QSDK r5 and HW-D builds booting). **For CR880x this last step
   is the one thing source review cannot prove**: it can only be
   confirmed by actually booting the 6.18 FIT (preferably the initramfs
   FIT from RAM first, which writes nothing to flash). Inferred risk
   is low — IPQ5000 + QSDK-era TZ is the same family — but it is not
   zero, and the failure mode is a hang at `Jumping to AARCH64 kernel
   via monitor` / `Can't boot kernel`, **not a flash brick**.

What would break the handoff (verified negatives):

- Defining `CONFIG_DISABLE_KERNEL64` in the port defconfig. (Do not.)
- A kernel whose Image header magic is absent (e.g. a 32-bit zImage,
  or a FIT load address that collides with the FIT staging buffer so
  decompression corrupts the header). (Not the case: load
  `0x41000000` ≠ staging `0x44000000`.)
- A monitor that fails the ARMv8-32 probe (hang). (Only provable by a
  real boot test.)

None of these is present in the HW-B/HW-D build as shipped.

## 5. TFTP + initramfs — the first-test vehicle

### 5.1 TFTP (verified)

`common/cmd_net.c` registers `tftpboot` unconditionally when the net
command set is built; HW-B and HW-D-production defconfigs both set
`CONFIG_CMD_NET=y`. `CONFIG_CMD_TFTPPUT` (upload) and
`CONFIG_CMD_TFTPSRV` (server) are explicitly **unset** in both — download
(`tftpboot`) is available, TFTP put/server are not. Rescue LAN defaults
give `serverip=192.168.10.2`, so from the U-Boot CLI (UART break during
the 3 s window, or the rescue page's webterm):

```
tftpboot 0x44000000 initramfs.itb
bootm 0x44000000#config@mp02.1
```

Inferred, not verified in source: no project doc or code path wires a
TFTP button into the rescue page itself; TFTP is a CLI/webterm
operation, not a rescue-page button.

### 5.2 Rescue-page initramfs upload (verified)

Upload flow `/upload` with type `initramfs` →
`failsafe_validate_image()` → `failsafe_validate_initramfs()` in
`board/qca/arm/common/failsafe.c`: must be a FIT image
(`FW_TYPE_FIT`, else `RET_WRONG_FW_TYPE`); under
`CONFIG_TARGET_IPQ5018_H3C_RT3000_B`: `"/upload owns
0x41000000..0x43000000; stage only at 0x44000000"` — checks
`rt3_hw_b_initramfs_range_valid()`,
`is_memory_region_available(RT3_HW_B_INITRAMFS_STAGE_START, data_size)`,
`rt3_hw_b_fit_extent_valid()`, `fit_check_format()`; on success
`rt3_hw_b_initramfs_record()`.

Limits (`include/rt3000_b_initramfs.h`, verified):
`RT3_HW_B_HTTP_INITRAMFS_LIMIT` = **32 MiB**,
`RT3_HW_B_INITRAMFS_SOURCE_START 0x41000000`,
`SOURCE_END 0x43000000`, `STAGE_START 0x44000000`, `STAGE_END
0x46000000`. On `/result` success with type `initramfs`,
`auto_reboot = true`; when the HTTP session closes, `failsafe.c` runs
`boot_from_mem((ulong)upload_data)` if `auto_action_pending`.

`boot_from_mem()` (HW-B branch, `board/qca/arm/common/failsafe.c`,
verified): validates via `failsafe_initramfs_is_validated()`;
`rt3_hw_b_ram_bootargs()` strips `ubi.mtd=` / `root=` / `rootfstype=` /
`rdinit=` / `rootwait` and appends `"rdinit=/init"`;
`failsafe_initramfs_invalidate()` (consume validation once);
`rt3_hw_b_stage_initramfs()` copies to `0x44000000`;
`snprintf(rcmd, "bootm 0x%lx", staged_addr)`;
`setenv("bootargs", ram_bootargs)`; `run_command(rcmd, 0)`;
`setenv("bootargs", original_bootargs)` on return.

So: **yes, it bootms a FIT from RAM, staged at `0x44000000`, with NO
`#config` suffix** — `bootm` picks the FIT's default/first config. For
a single-config FIT (`config@mp02.1` only) that is unambiguous; for
safety the port should either keep the FIT single-config (already the
case) or patch `boot_from_mem()` to append `#config@mp02.1` (inferred
recommendation; the bare-`bootm` behavior on a multi-config FIT was not
traced to a definitive generic-`bootm` default rule in this pass).
**Nothing is written to flash by this path** — it is the correct first
test vehicle for the CR880x 6.18 FIT + monitor handoff, and the same
path doubles as the recovery route for testing later kernel builds.

Address-collision note (not a bug, just sequencing): `0x44000000` is
simultaneously `CONFIG_SYS_LOAD_ADDR` (flash-boot FIT staging), the
firmware-upload buffer base (`net/httpd.c`), and the initramfs stage
address — these uses are sequential, never concurrent. The 32 MiB HTTP
initramfs limit bounds the CR880x test FIT: the Build #6 `initramfs.itb`
(19,347,884 B) is under 32 MiB, so it fits the HTTP initramfs path.

## 6. Web rescue — operations inventory (verified)

Entry paths (all landing on `httpd` at 192.168.10.1/24, serverip
192.168.10.2):

- (a) `main_loop()` pre-autoboot check — `common/main.c`: under
  `CONFIG_HTTPD`, `reload_mibib_from_flash_and_set_default_flash_type_in_9008_mode()`;
  `do_network_check()`; `do_httpd_check()`. `lib/ipq_api.c`
  `do_httpd_check()`: if `check_9008_mode_and_failsafe_env()` ||
  `is_any_button_pressed_for_enough_time()` → `run_command("httpd",
  0); cli_loop()`. Triggers: 9008/download mode, a `failsafe` env var,
  or a button held long enough. For HW-B production builds the button
  scan is **RESET-only** (`lib/ipq_api.c` `is_any_button_pressed()`:
  under `TARGET_IPQ5018_H3C_RT3000_B || H3C_HW_C_PRODUCTION_PORT ||
  H3C_HW_D_PRODUCTION_PORT`, "HW-B and C production recovery are
  RESET-only; WPS/MESH remains a normal key" — skips non-`"reset"`
  nodes). Hold is a 3-second countdown (counter = 3, 1 s per step,
  power LED blinking) in `is_any_button_pressed_for_enough_time()`;
  releasing early aborts. RESET GPIO comes from the board DTS `/keys`
  node — HW-B: reset GPIO 34, active-low (WPS/MESH GPIO 38, ignored for
  recovery on HW-B). **CR880x port must change this to the CR880x RESET
  GPIO and verify the active level — copying GPIO 34 blindly is
  unsafe** (inferred risk, grounded in the DTS-driven lookup).
- (b) Release-build autoboot policy — §1 above.
- (c) Boot failure fallback — `do_bootipq()` failure → `httpd` (+
  `cli_loop()`, or `h3c_boot_recovery()` on release builds). Recovery
  LAN is fixed in `include/configs/ipq5018.h` (comment: "The four H3C
  boards (HW-A/B/C/D) share one recovery LAN: 192.168.10.1/24";
  `CONFIG_IPADDR 192.168.10.1`, `CONFIG_SERVERIP 192.168.10.2`) and
  re-asserted in RAM only (never saved) before `httpd` starts, because
  the preserved OEM env ships `ipaddr=192.168.10.10`. HW-B production
  recovery uses `eth1` (QCA8337 LAN) with `ethrotate=no`.

Rescue page operations (verified handler inventory):

| Operation | Handler | Notes |
|---|---|---|
| Flash firmware | POST `/firmware/validate` + `/firmware/write`, `failsafe/modules/firmware_rt3000_b.c` | Token-gated, one-shot token; writes the extracted UBI image into the chosen slot; never runs a firmware flash script |
| Dual-slot view/select + boot one slot now | `failsafe/modules/slots_rt3000_b.c` (`boot_command = "bootipq <part_name>"` per slot); POST `/boot/default`, `failsafe/modules/boot_default_rt3000_b.c` | Default = BOOTCONFIG selector; changing it rewrites BOOTCONFIG |
| Merge dual slots → one 80 MiB partition | Layout mode `RT3_LAYOUT_SINGLE`, `lib/rt3000_b_layout.c` | H3C "single" = 80 MiB, **not** the CR880x 116.5 MiB merged partition |
| Flash U-Boot (both APPSBL slots) | Metadata path `/upload` (validate) + `/write` (commit), `failsafe/modules/metadata_rt3000_b.c`, kind `RT3_MD_UBOOT`, target `"0:APPSBL + 0:APPSBL_1"` | Commit-token gated; ELF→MBN conversion in-tree |
| Full-flash backup | GET `/backup`, `failsafe/modules/backup.c`; GET `/uboot/backup/appsbl.bin`, `/uboot/backup/appsbl_1.bin` | — |
| Write back ART / CDT / MIBIB | Metadata path, kinds `RT3_MD_ART` (`0:ART`), `RT3_MD_CDT` (`0:CDT` + `0:CDT_1`), `RT3_MD_MIBIB` (`0:MIBIB`); legacy `/upload` types `art`/`cdt`/`ptable` in `failsafe/modules/upgrade.c` | MIBIB write is offered (`ptable_write_supported:true` in `/firmware/layout` for non-read-only builds) — **port recommendation: disable it** (see `04-merged-layout-decision.md`) |
| Load initramfs (RAM boot) | `/upload` type `initramfs` + `/result`, `failsafe/modules/upgrade.c` + `board/qca/arm/common/failsafe.c:boot_from_mem()` | §5.2 above; nothing written to flash |
| Env / MAC / network / syslog / webterm / reboot | `/env/*`, `/mac/*`, `/network/*`, `/syslog`, webterm, `/reboot` handlers | — |
| U-Boot update on NOR-rescue / RAM variants | `failsafe/modules/nor_upgrade.c` (`/nor/validate`, `/nor/write`) | Only for HW-D NOR-rescue / service variants, **not** the NAND production path |
| Legacy `/upload` write path on HW-B production | `failsafe_write_image()` in `board/qca/arm/common/failsafe.c` | Returns `-EROFS` (`"read_only_stage0"`) for HW-B — firmware/U-Boot/ART/CDT/MIBIB writes on a production HW-B build go through the metadata (`/upload`→`/write`) or firmware (`/firmware/*`) paths above, not the legacy write path. Initramfs is the exception (handled in `/result`). |

## 7. H3C-specific checks that must be removed/adapted for CR880x

1. **U-Boot (APPSBL) board-identity gate — MUST be replaced.**
   `failsafe/modules/rt3000_b_metadata_core.c` `fdt_board()`: checks
   the uploaded U-Boot ELF's embedded control FDT `host_name` against
   `"H3C HW-A"` / `"H3C HW-B"` / `"H3C HW-C"` and the machid (board 1 →
   `0x08040001`, board 2 → `0x08040000`, board 4 → `0x08040101`); if
   `!board || !cb || board != cb || !machid_seen` → `-1`. A CR880x
   U-Boot (different `host_name`, CR880x machid) would be refused
   as-is. Port: add a CR880x board-name/machid entry (recommended: a
   CR880x-only allowlist, so a stray H3C image cannot be flashed to a
   CR880x), not a blanket removal of all checks. The same file's
   `rt3_md_prepare_elf()` (ELF→MBN-v3 conversion, mirrored by
   `release-tools/appsbl_packager.py`) enforces the H3C APPSBL container:
   stripped ARM ELF32, entry/load `0x4a920000`, one file-backed LOAD,
   `0x140000`-byte partition. Those container facts are SoC-family
   facts, not H3C-brand facts, and carry over to CR880x (APPSBL
   partitions are `0x140000` — verified from the device map).
2. **H3C OEM firmware SHA-256 catalog — does NOT block third-party
   FIT, but is H3C-only.** `failsafe/modules/firmware_rt3000_b.c`
   `fw_catalog_match()`: matches by size + SHA-256 against
   `rt3_oem_fw_catalog`. `fw_extract_input()` accepts three shapes in
   order: (1) raw UBI image (`ubi_unidentified`); (2) H3C OEM package
   matching the catalog by size+SHA-256, from which the inner UBI is
   extracted and its own SHA-256 re-checked
   (`h3c_rt3000_oem_ubi`); (3) QSDK FIT containing a UBI image
   (`qsdk_fit_ubi` — "QSDK upgrade package (e.g. third-party
   firmware): write its one UBI image to the chosen slot; its flash
   script is never run"). Anything else → `-EPERM`. An unknown
   `H3C_`-prefixed package is explicitly refused with 422 "unknown H3C
   OEM package". **Verified consequence: an OpenWrt FIT firmware is
   not SHA-blocked; the catalog (generated by
   `failsafe/modules/generate_firmware_oem_catalog.py` into
   `firmware_oem_catalog.h`) is simply irrelevant for it and should be
   dropped or left inert in the port — but the UBI validation and
   layout/geometry gates in the same file still apply.**
3. **Layout/geometry gates — THE blocker for the CR880x merged
   layout.** `fw_write_handler()` re-validates the layout at write time
   and refuses on any change (409 "layout changed since validation"),
   and `fw_target_geometry()` requires 2048-byte pages, 128 KiB erase
   blocks, and a partition size that is a whole number of PEBs within
   flash. The layout itself (`lib/rt3000_b_layout.c`) is hardcoded to
   H3C geometry: `RT3_ROOTFS_OFFSET 0x00900000`,
   `RT3_DUAL_SIZE 0x02800000` (40 MiB),
   `RT3_SINGLE_SIZE 0x05000000` (80 MiB). Dual = `rootfs` + `rootfs_1`,
   40 MiB each at `0x900000` / `0x3100000` (either order); single = one
   80 MiB `rootfs` at `0x900000`; anything else →
   `RT3_LAYOUT_UNSUPPORTED` → boot and firmware-write both refuse.
   **The CR880x merged partition (116.5 MiB single `rootfs`) matches
   NEITHER shape, so the H3C layout module, the firmware-write path,
   and the boot-slot resolver all refuse it as-is. This is the single
   largest code change the port needs in the web/boot area: generalize
   `rt3_layout_read()` (or add a CR880x layout mode) to accept one
   116.5 MiB `rootfs` extent at the CR880x SMEM offset, and keep the
   "refuse anything else" posture.** The page/PEB geometry (2048 /
   128 KiB) itself matches the CR880x SPI NAND, so no change is needed
   there (verified against the merged-layout geometry).
4. **NAND/ECC + profile gates.** `CONFIG_H3C_NAND_ECC_COMPAT`:
   `h3c_nand_ecc_ready()` must pass or `bootipq` refuses with "H3C
   NAND: format unknown or conflicting; refuse kernel boot" and the
   device stays in recovery. The NAND profile ID / source mask / ECC-bits
   Kconfig options pin a build to one H3C OEM NAND source variant. The
   port must re-derive these for the CR880x NAND chip (JEDEC ID / ECC
   mode actually fitted) rather than copying the HW-B GD5F1GQ5REYIG
   profile. (Gate mechanism verified; porting work inferred.)
5. **Board-label strings and DTS identity.**
   `include/h3c_board_profile.h` (`H3C_BOARD_LABEL`,
   `H3C_BOARD_FAMILY`, `H3C_RESET_GPIO 34`, `H3C_WPS_GPIO 38`), the
   control DTS files (HW-B: `host_name "H3C HW-B"`, `model "H3C HW-B"`,
   `compatible "h3c,rt3000-b"`, machid `0x08040000`, `config_name
   "config@mp02.1"`), LED GPIOs, and the OEM FIT-compat strings in
   `cmd_bootqca.c` (`qcom,ipq5018-mp02.1`, `config@mp02.1`) are all H3C
   HW-B/D specific. For CR880x they must become a CR880x DTS/label set;
   the `config@mp02.1` name itself can stay **only** because the CR880x
   kernel FIT to be booted already uses that exact config name — a
   fortunate coincidence, not a reason to keep the H3C labels.

## 8. MBN packager (for the port's output — verified)

`release-tools/appsbl_packager.py`: input = stripped little-endian ARM
ELF32 U-Boot image. Output 1: `appsbl.mbn` — normalized Qualcomm MBN-v3
byte layout, built by the script (not by Qualcomm's `elftombn.py` /
`mbn_tools.py`, which the project deliberately does not use). Output 2
(optional `--partition`): the same MBN padded with `0xff` to exactly
`0x140000` bytes = the APPSBL partition image. Hardcoded container
facts: `LOAD_ADDRESS = 0x4A920000`, `HASH_OFFSET = 0x1000`,
`HASH_SIZE = 0xA8`, `LOAD_OFFSET = 0x3000`,
`PARTITION_SIZE = 0x140000`; `package_elf()`: four program headers;
LOAD at file offset `0x3000`; MBN-v3 hash table at `0x1000`, length
`0xa8`, SHA-256 of the `0xb4`-byte metadata header + LOAD bytes;
header tuples `(0,0,0,0,0xB4,0,0x07000000,0)`,
`(0,HASH_OFFSET,hash_address,hash_address,HASH_SIZE,0x1000,0x02200000,0x1000)`,
`(PT_LOAD,LOAD_OFFSET,LOAD_ADDRESS,LOAD_ADDRESS,len(load),len(load),7,0x1000)`,
`(PT_GNU_STACK,0x2000,0,0,0,0,7,0x10)`. Validation enforced by the
script (rejects, never truncates): exactly one file-backed LOAD segment
+ the known empty PT_GNU_STACK header; entry and LOAD vaddr/paddr must
equal `0x4A920000`; no BSS-backed content; LOAD must fit below
`0x4AA00000` (`CONFIG_UBOOT_END_ADDR` in `include/configs/ipq5018.h`);
final MBN must fit in `0x140000`. `--board` is a provenance label only
— the script explicitly does **not** inspect or prove board identity,
NAND/ECC profile, or slot binding.

**What a CR880x build would need to change: nothing in the packaging
format itself, provided two facts hold** (both verified from the
device's own map, not from this tree): the CR880x APPSBL partitions are
`0x140000` bytes (matches `PARTITION_SIZE`), and the ported U-Boot
links at `0x4A920000` (the standard QSDK APPSBL text base in
`ipq5018.h`; the CR880x trigsoft U-Boot occupies the same APPSBL slots,
so the same load address is expected — **to be confirmed against the
CR880x build's link map, not assumed**). What changes is everything
around the packager: the input ELF must be the CR880x build (CR880x
DTS, CR880x GPIO/LED/NAND profile, CR880x layout mode), and the
in-U-Boot install gate must accept the CR880x board identity. The
script's own README warns that a release driver must validate board
provenance independently before invoking it.
