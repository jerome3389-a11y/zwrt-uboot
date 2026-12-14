# CR880x web U-Boot port — porting analysis note

Source: FlyFish-go/H3C-NX30-Uboot, cloned to `h3c-nx30-uboot/` (HEAD `e904e67f`,
2026-10-31; U-Boot tree in `u-boot-2016/`). QSDK U-Boot 2016, 32-bit ARMv7.
Port target: **Xiaomi CR880x, M79 A版 — SoC IPQ5000, switch QCA8337, SPI NAND
128 MiB (128 KiB erase, 2048-byte pages), merged layout (single firmware
partition 116.5 MiB named `rootfs`, UBI volumes kernel/rootfs/rootfs_data),
stock SBL untouched.** Kernel to boot later: aarch64 OpenWrt 6.18 FIT,
single config `config@mp02.1`, load `0x41000000`, gzip, crc32+sha1, no
signatures.

Status markers used in this note and all port docs: **Verified** = read in
the source tree (path + line quoted where it matters). **Inferred** = a
conclusion drawn from verified code, marked as such. Nothing here has been
built, flashed, or tested on hardware.

## 1. What the H3C project is

A QSDK U-Boot 2016 tree plus a web rescue layer ("failsafe") and a release
build wrapper, for four H3C IPQ50xx boards. Upstream layout is preserved
(`u-boot-2016/` is a normal U-Boot tree); H3C's additions are: board
defconfigs + DTS files, `include/configs/ipq5018.h` conditionals,
`failsafe/` (web rescue), `lib/h3c_*.c` + `include/h3c_*.h` (boot policy,
NAND ECC, board profile), NAND catalog hooks in `drivers/mtd/nand/qpic_nand.c`,
and `release-tools/appsbl_packager.py` (MBN packager). Web rescue: reset-held
boot → `http://192.168.10.1` (DHCP server on the rescue LAN), flash firmware
/ flash U-Boot / full-flash backup / write back ART-CDT-MIBIB / load
initramfs / dual-slot selection / merge slots into one big partition — all
without TTL. Companion firmware project (H3C-RT3000-Product-R1) is QSDK 11.5 /
OpenWrt 21.02, NSS, ~940 Mbps NAT — not part of this port.

## 2. Hardware classification — why HW-B/HW-D, never HW-A

Verified from `docs/HARDWARE.md` (2026-10-19) and SoC top markings:

| HW | Board | SoC | DDR | Switch | machid | OEM control FDT / FIT config |
|---|---|---|---|---|---|---|
| A | long board | IPQ5018 | external | QCA8337 | `0x08040001` | MP03.1 / `config@mp03.1` |
| **B** | **short board (RT3000)** | **IPQ5000** | **integrated DDR3L, 256 MiB** | **QCA8337** | `0x08040000` | **MP02.1 / `config@mp02.1`** |
| C | long board | IPQ5018 | external | RTL8367S | `0x08040101` | MP03.1-C2 / `config@mp03.1-c2` |
| **D** | **NX30-type long board** | **IPQ5000** | **integrated DDR** | **QCA8337** | `0x08040000` | **MP02.1 / `config@mp02.1`** |

Two traps, both verified in the doc:

- The `ipq5018_*` filename/defconfig prefix is a **software family name**,
  not the SoC. HW-B/D are IPQ5000 despite the prefix ("不能因为这些字符串
  就否定实物 HW-B/D 为 IPQ5000 的结论"). Choose the base from the Kconfig
  help text / DTS / HARDWARE.md, never from the filename.
- machid `0x08040000` does **not** distinguish B from D. Both boards' SBLs
  report it (same CDT tuple `[2,8,4,0,0]`). B vs D is distinguished only at
  **build time** (different defconfig → different DTS compiled into the
  single-entry `dtb_combined.bin`). There is no runtime GPIO-strap board
  detection in this tree (verified by grep). **Port consequence:** the
  CR880x build is likewise distinguished by its own defconfig/DTS, not by
  machid. The CR880x stock SBL's reported machid is still unknown (open
  question Q1); a single-DTB build falls back to its one DTB on mismatch
  (`WARNING: No matching DTB found, using first DTB as fallback`), so a
  machid mismatch is a build-time table-entry issue, not a boot failure —
  but `build-release.sh`'s DTB extraction requires the table machid to
  equal the script's letter machid, so Q1 must still be answered before
  building.

HW-A is the wrong base on every axis: IPQ5018 (not IPQ5000), external DDR
(512 MiB in its DTS), machid `0x08040001`, FIT config `config@mp03.1`,
reset GPIO 27 (vs 34 for B/D). HW-C is wrong for the additional reason of
the RTL8367S switch.

## 3. Build system

### 3.1 Entry point: `build-release.sh` (repo root, verified in full)

Usage: `CROSS_COMPILE=<prefix> ./build-release.sh A|B|C|D <new-output-dir>`.

Board dispatch (verbatim):

```sh
A) name="ipq5018-h3c-hw-a"; config="ipq5018_h3c_hw_a_production_defconfig"; target="CONFIG_TARGET_IPQ5018_H3C_HW_A"; machid="0x08040001" ;;
B) name="ipq5018-h3c_rt3000-b"; config="ipq5018_h3c_rt3000_b_defconfig"; target="CONFIG_TARGET_IPQ5018_H3C_RT3000_B"; machid="0x08040000" ;;
C) name="ipq5018-h3c-hw-c"; config="ipq5018_h3c_hw_c_production_defconfig"; target="CONFIG_TARGET_IPQ5018_H3C_HW_C"; machid="0x08040101" ;;
D) name="ipq5018-h3c-hw-d"; config="ipq5018_h3c_hw_d_production_defconfig"; target="CONFIG_TARGET_IPQ5018_H3C_HW_D"; machid="0x08040000" ;;
```

Steps, in order:

1. Requires `CROSS_COMPILE` (checks `gcc/ld/strip/nm`) and host
   `make/python3/sha256sum`. Output dir must be absolute, must not exist,
   and must be outside the source tree.
2. Pins source identity explicitly (no `.git` inference):
   `SOURCE_REVISION` (default `b0383f96…`, the pre.2 snapshot id) and
   `SOURCE_DATE_EPOCH` (default `1792195200`), passed to Kbuild as
   `GIT_HASH/GIT_DIRTY=0/GIT_VERSION`.
3. Host-libc probe: U-Boot 2016 host tools need BSD `strlcpy`/`strlcat`;
   falls back to `-lbsd` / `-l:libbsd.so.0`, else errors out.
4. `make O="$build" "$config"`, then **forces** the release policy by
   editing `.config`: `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y`.
5. Optional NAND pin — all four env vars must be present together, else
   exit 2: `H3C_NAND_PROFILE_ID` (`^h3c-oem-[a-z0-9-]+$`),
   `H3C_NAND_SOURCE_MASK` (`1|2|4|8|16`),
   `H3C_NAND_LOAD_ECC_BITS` (`4|8`),
   `H3C_NAND_STORAGE_ECC_BITS` (must equal load). Script comment:
   "A profile pin selects a reviewed OEM NAND format; it never converts
   ECC."
6. Text base: flash `0x4A920000`, RAM-rescue `0x49A20000` (with
   `CONFIG_H3C_RAM_RESCUE=y`). Final link:
   `make -j1 LDFLAGS_u-boot="-pie --gc-sections --nmagic -Ttext $text_base"`.
7. Post-`olddefconfig` assertions (build fails if missing):
   `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y`, `$target=y`,
   `CONFIG_H3C_IPQ5018_COMMON=y`,
   `CONFIG_DEFAULT_DEVICE_TREE="$name"`, and `$name` present in
   `u-boot-2016/arch/arm/dts/Makefile`.
8. D-only symbol check: `nm` must find `h3c_release_autoboot`,
   `h3c_boot_recovery`, `h3c_boot_decide`, `h3c_boot_sample_reset`,
   `h3c_boot_load_failed` in the linked `u-boot` (the symbols link for B
   too, but only the D build verifies them — the CR880x letter should
   copy this check).
9. DTB extraction: `dtb_combined.bin` is validated by inline Python
   (exactly one table entry; entry machid must equal the script's
   `$machid`; entry must point at FDT magic `0xD00DFEED`); the single FDT
   is written out as `$name.packed.dtb`.
10. Packaging (flash profile only; RAM-rescue skips it):
    `python3 release-tools/appsbl_packager.py <strip.elf> appsbl.mbn
    --partition appsbl.partition.bin --board <letter>`.

The older `build.sh` (multi-platform uBootKit-style script) is **not** the
H3C entry point and is not used by this port.

### 3.2 Toolchain (verified from `docs/BUILDING.md`)

OpenWrt **GCC 8.4.0 (r16847-f8282da11e) + binutils 2.34**, target
`arm_cortex-a7+neon-vfpv4`, musl, EABI, OpenWrt 21.02 SDK. The doc states
**no verified public download URL is provided** — obtain the toolchain
independently. Do NOT use GCC 5.2.0 / binutils 2.24 (pre.1 combo: result
~7–8 KB larger, digests differ) and do NOT use the clone's `staging_dir/`
toolchain (`toolchain-arm_cortex-a7_gcc-5.2.0_musl-1.1.16_eabi` — that is
the pre.1 toolchain). `KCFLAGS="-ffile-prefix-map=$PWD/=/build/"` is
required for byte-identical rebuilds (else the local path is baked into
the binary). Byte-identity with H3C's published candidates does not
matter for CR880x (different board), but a working, reproducible build
does.

### 3.3 Output artifacts (flash profile)

`h3c-hw-<letter>-common-release.elf` / `.strip.elf` (linked at
`0x4A920000`), `dtb_combined.bin` (+ `.gz`), `<name>.packed.dtb`,
`appsbl.mbn`, `appsbl.partition.bin`, `build.config`, `toolchain.txt`,
`provenance.json`, `SHA256SUMS`. RAM-rescue profile: only the
`.strip.elf` (loaded by an installed U-Boot via `bootelf`).

### 3.4 MBN packager (`release-tools/appsbl_packager.py`, verified)

Independent Python MBN-v3 packager (Qualcomm's `elftombn.py`/`mbn_tools.py`
are deliberately not used). Hardcoded container facts:

```python
LOAD_ADDRESS = 0x4A920000
HASH_OFFSET = 0x1000
HASH_SIZE = 0xA8
LOAD_OFFSET = 0x3000
PARTITION_SIZE = 0x140000
```

Requires a stripped ARM ELF32 with entry `== 0x4A920000`, exactly one LOAD
plus one GNU_STACK header, identity-mapped RWX LOAD, payload below
`0x4AA00000` and within `PARTITION_SIZE - LOAD_OFFSET`. The `--partition`
image is `0xff`-padded to exactly `0x140000` bytes (1,310,720 B) —
**exactly the CR880x APPSBL slot size** (mtd11/mtd12 `0:APPSBL`/
`0:APPSBL_1` are `0x140000` in the running device's map), so no packaging
size change is needed. The `--board` argument is `choices=("A","B","C","D")`
and is only a recorded provenance label ("board identity must be verified
from build provenance") — a new letter requires extending this tuple;
reusing an existing letter would mislabel provenance and is not
recommended.

## 4. Board structure — where a "board" lives

There is **no per-board C directory**: `u-boot-2016/board/ipq5018/`
contains only `Kconfig`. Shared board code lives in
`u-boot-2016/board/qca/arm/ipq5018/` (`ipq5018.c`, `clock.c`, …) and
`u-boot-2016/board/qca/arm/common/` (`board_init.c`, `cmd_bootqca.c`,
`fdt_fixup.c`, `env.c`). A board is therefore expressed as:

- **Kconfig target** (`board/ipq5018/Kconfig`, `H3C hardware identity`
  choice): `TARGET_IPQ5018_H3C_RT3000_B` (`select H3C_DEFAULT_WEB`),
  `TARGET_IPQ5018_H3C_HW_A/C/D` (+ production-port symbols for A/C/D;
  B has no port symbol — its target alone suffices).
- **defconfig** (`configs/ipq5018_*_defconfig`): target symbol, DTB name,
  localversion, prompt, feature set (see §5).
- **DTS** (`arch/arm/dts/ipq5018-h3c-*.dts`, all `#include
  "ipq5018-soc.dtsi"`): identity (`host_name`, `model`, `compatible`,
  `machid`, `config_name`), keys, LEDs, UART/NAND/MDIO pinmux, switch
  config. Makefile entry per board (asserted by `build-release.sh`).
- **Shared header conditionals** (`include/configs/ipq5018.h`): recovery
  LAN, boot command, text bases, rootfs partition name, per-board feature
  gates.
- **H3C policy code** (`lib/h3c_boot_policy*.c`,
  `include/h3c_board_profile.h`, `failsafe/modules/`): boot decision,
  reset-GPIO policy, web handlers — gated on the Kconfig target.
- **NAND profile** (`include/h3c_nand_catalog.h` row +
  `drivers/mtd/nand/qpic_nand.c` descriptor + 4 Kconfig env vars).

Shared gates (verified): `H3C_IPQ5018_COMMON` (default y for B, A/C/D
production ports, RAM variants), `H3C_RELEASE_SYSTEM_DEFAULT` (depends on
B or A/C/D production ports; forced y by `build-release.sh`),
`H3C_NAND_PROFILE_ID` / `H3C_NAND_SOURCE_MASK` /
`H3C_NAND_LOAD_ECC_BITS` / `H3C_NAND_STORAGE_ECC_BITS` (under COMMON),
`H3C_RAM_RESCUE` (link at `0x49A20000` so an installed U-Boot at
`0x4A920000` can load the ELF).

## 5. Defconfigs — HW-B vs HW-D vs base (verified by diff)

All H3C production defconfigs share: `CONFIG_ARM=y`, `CONFIG_CPU_V7=y`
(32-bit ARMv7 — the U-Boot is 32-bit; the 64-bit kernel is booted via the
monitor handoff, see `03-boot-compatibility.md`), `CONFIG_ARCH_IPQ5018=y`,
`CONFIG_FIT=y`, `CONFIG_FIT_VERBOSE=y`, `# CONFIG_FIT_SIGNATURE is not set`
(unsigned FIT — matches the target kernel FIT),
`CONFIG_NAND_FLASH=y`, `CONFIG_QPIC_SERIAL=y` (QPIC serial/SPI NAND),
`CONFIG_SYS_THUMB_BUILD=y`, `CONFIG_FAILSAFE_MAC_MANAGEMENT=y`,
`CONFIG_MAC_TYPE_ASCII=y`, `CONFIG_MAC_PART_NAME="0:APPSBLENV"`,
`CONFIG_MAC_LABEL="ethaddr"`, `CONFIG_MAC_COUNT=1` (MAC from the APPSBLENV
partition — CR880x also has `0:APPSBLENV` at mtd10, so this transfers).

HW-B vs HW-D complete diff (only differences):

```
target:      CONFIG_TARGET_IPQ5018_H3C_RT3000_B  ->  CONFIG_TARGET_IPQ5018_H3C_HW_D
DTB:         "ipq5018-h3c_rt3000-b"             ->  "ipq5018-h3c-hw-d"
localversion:"-h3c-common4"                     ->  "-h3c-common4-bridge10"
prompt:      "RT3000-B# "                        ->  "H3C# "
CMD_FLASH:   y                                   ->  not set
CMD_NAND:    not set                             ->  y
CMD_SF:      not set                             ->  y
CMD_SPI:     not set                             ->  y
CMD_PING:    not set                             ->  y
SHA1:        not set                             ->  y
CMD_HASH:    (absent)                            ->  y
H3C_HW_D_PRODUCTION_PORT: (absent)               ->  y
```

HW-B vs base `ipq5018_defconfig`: H3C = base **minus** USB/PCI/I2C/PHY
features (QCA8081/QCA8033 PHY, IPQ_TZT, USB/XHCI, PCI, I2C) and **plus** a
board DTS, failsafe MAC from APPSBLENV, SHA-256. Notably the base's
`CONFIG_UBI_WRITE=y` is turned **off** in both H3C boards — firmware writes
go through the failsafe layer's checked windows, not the generic CLI.

**Base choice for the port (resolved): HW-B, with D's SHA1 + debug
commands cherry-picked.** Rationale: B is the leaner base (no
storage-port/service/NOR-rescue layers to untangle; its boot path
`rt3000b_prepare_boot_slot` is the directly reusable SINGLE-layout
mechanism — see `03-boot-compatibility.md`); D's only advantages are its
newer web revision (`-bridge10`) and its NAND/SPI/PING/HASH commands plus
SHA-1, all of which can be added to a B-derived defconfig à la carte.
The decisive cherry-pick is **SHA-1**: the target kernel FIT hashes are
crc32+sha1, and a B-pure build (SHA-1 off) risks failing FIT hash
verification on the sha1 node, while D (SHA-1 on) covers both. The CR880x
defconfig therefore enables `CONFIG_SHA1=y` regardless of base.

## 6. GPIO / LED / button / reset — file map (verified)

| Function | Location | Detail |
|---|---|---|
| Reset-GPIO policy (boot-time) | `lib/h3c_boot_policy_core.c` (`h3c_boot_reset_gpio`, `h3c_boot_sample_reset`) + `lib/h3c_boot_policy.c` (`release_reset`) | B/D → GPIO 34, A/C → GPIO 27; sampled at boot (up to 20 reads, 10 ms apart; 5 stable samples decide HELD=0 vs RELEASED=1; anything else = UNKNOWN, fail-closed → web recovery). Input pull-up, 8 mA, OE disable. |
| Reset-GPIO constants (web layer) | `include/h3c_board_profile.h` | `H3C_RESET_GPIO 34`, `H3C_WPS_GPIO 38` — shared by B and D (no per-board split). Also `H3C_BOARD_LABEL` / `H3C_BOARD_FAMILY` per Kconfig target. |
| Button state web endpoint | `failsafe/modules/buttons_rt3000_b.c` (GET `/board/buttons` only; samples 34/38, `pressed` when level is LOW) | Included for B **and** D-production via `failsafe/modules/Makefile` gates. A/C have separate files (`buttons_h3c_hw_a.c`: reset 27, WPS 38). |
| LEDs | DTS only | **No C consumer of the DTS `leds` node was found** in `board/qca/arm/`, `failsafe/`, or `lib/`, and `CONFIG_LED` is **not set** in B or D defconfigs. LED GPIOs (green 24 / red 23, active-high) are DTS-declared pin data only in this tree — do not assume a `led` driver exists. |
| Switch/PHY reset | `board/qca/arm/ipq5018/ipq5018.c` (`reset_8033_phy_gpio()`, `reset_rtl8367s_gpio()`, …) | Generic helpers driven from DTS `gmac_cfg` properties, not board files. |
| UART/NAND/MDIO pinmux | DTS `serial_gpio`, `nand_gpio`, `ext_mdio_gpio` | Consumed by `ipq5018.c` via `qca_gpio_init()` on DTS subnodes. |

B/D shared GPIO values (verified): RESET 34, WPS 38 (active-low, pull-up),
green LED 24, red LED 23 (active-high), UART RX 28 / TX 29 (func 3),
serial mux 20/21, QSPI NAND DAT 4–7 / CS 8 / CLK 9 (func 2), MDIO 36/37,
switch GPIO 26. **None of these are CR880x facts** — every one must be
verified against the CR880x board (hzyitc ax3000 DTS is the reference to
check first; hardware probing second). Copying GPIO 34/38 blindly is
unsafe: the boot-time reset sampling and the web recovery entry both
depend on the reset GPIO being correct.

## 7. DTS — B vs D (verified by diff)

Identical: SoC include, console UART pins, QSPI NAND pins, `gmac_cfg` bases
(`gmac1 0x39C00000` PHY 7; `gmac2 0x39D00000`, `mac_pwr 0xaa545`,
`s17c_switch_enable 1`, `switch_gpio 26`, `ext_mdio_gpio <36 37>`),
aliases (`console /serial@78AF000`, `nand /nand-controller@79B0000`).

Differences: (1) identity block (family string, compatible, host_name —
D's is the desensitized `BOOTBRIDGE-HW-D`); (2) buttons node form (B: full
`gpio-keys` node with `active_level`; D: terse form, same GPIOs);
(3) LEDs (B: `system-green-a`/`power-red-a`, no-pull, plus aux 19/17 held
off; D: `system-green`/`power-red`, pull-up, no aux); (4) **switch ports
— the only functional topology difference**: B `switch_port_count = <3>;
switch_phy_address = <1 2 3>;` (PHY0/4 disconnected) vs D
`switch_port_count = <4>; switch_phy_address = <0 1 2 3>;`.

NAND node (identical in B and D): enables `nand-controller@79B0000` with
the QSPI pinmux above. **No per-chip geometry in the DTS** (no
page/erase/ECC properties) — geometry/ECC come from the QPIC driver
descriptor table plus the H3C catalog (§8). The CR880x DTS NAND node can
likely be copied verbatim **if** its QSPI pins match (4–9, func 2) — a
hardware fact to verify, not something this source can confirm.

## 8. NAND profiles (verified)

Catalog: `u-boot-2016/include/h3c_nand_catalog.h`, **20 rows**, all
`page_bytes = 2048`, `pages_per_block = 64`, `erase_bytes = 131072`
(128 KiB); 18 rows 128 MiB, 2 rows 256 MiB. Row naming:
`h3c-oem-<2-byte-JEDEC-ID-hex>-<size>m-2k-sp<spare>` (occasional suffixes).
Geometry alone never selects a row — JEDEC ID prefix + spare size + model
string do. Masks: ECC mode4 `0x01`, mode8 `0x02`; sources APPSBL_A0 `0x01`,
A1 `0x02`, B `0x04`, D `0x08`, C `0x10`; OOB fields 64 `0x01`, 128 `0x02`,
256 `0x04`; capabilities `0x3f` = full row (256 MiB rows `0x1f`, lacking
`D_LAYOUT_GEOMETRY`). Spare pattern: `sp64` rows `qpic_mtd_oob_ecc4 = 64`,
`qpic_mtd_oob_ecc8 = 0`; `sp128` rows `64` / `80`.

Consumers (only three, verified by grep):

1. `drivers/mtd/nand/qpic_nand.c` (`qpic_nand_select_source_profile`):
   unpinned → legacy scan for a unique row matching QPIC descriptor ID +
   model (ambiguous/mismatched → `-EINVAL`, fail-closed). Pinned →
   `h3c_nand_catalog_by_profile_id()` + checks (row ID == descriptor ID,
   model match, single-bit source mask within the row's
   `appsbl_source_mask`, load == storage ECC, ECC bit in
   `runtime_ecc_mode_mask` and `appsbl_ecc_mode_mask`, source bit in the
   per-ECC source mask). Pinned QPIC start ECC is forced to
   `CONFIG_H3C_NAND_STORAGE_ECC_BITS`. **Pinning does not add a chip to
   the QPIC descriptor table** — the chip must already be described in
   `qpic_serial_nand_params` (ID + name); if the CR880x NAND chip is
   absent there, a catalog row alone fails the model match.
2. `lib/h3c_nand_ecc.c` (runtime ECC-compat state machine,
   `CONFIG_H3C_NAND_ECC_COMPAT` default y): pinned → verifies the full
   runtime tuple (ID, model, capacity, page, erase, spare, MTD ecc_strength
   4 or 8, `qpic_mtd_oob_ecc4/8 == mtd->oobsize`); unpinned → model match.
   Two chips have dedicated constants (GD5F1GQ5REYIG C8:41, W25N01GWZEIG
   EF:BA:21); everything else gets `profile = 100 + catalog_index`.
3. `failsafe/modules/h3c_build_id.c` — build-identity string only, no
   functional effect.

ECC8-admitting 128 MiB rows (relevant shortlist for an 8-bit-ECC target):
`h3c-oem-c841-128m-2k-sp128` (GD5F1GQ5REYIG, dual ECC4+ECC8 — the RT3000-B
part), `2c15`, `98d2`, `c881`, `c8c1`, `e5a4`, `a1a5-…-p2048-e131072`
(FM25LS01). **No row may be reused for CR880x unless its chip ID, model,
and spare match exactly** — the QPIC consumer checks ID + model +
geometry and fails closed on mismatch.

**No ECC conversion is performed anywhere** (script comment and Kconfig
help both say so). If the CR880x stock chain stores APPSBL at a different
ECC than the new U-Boot expects, the SBL will fail to load it. The profile
must match the existing chain, not the desired one.

## 9. Web rescue — structure (summary; detail in `03-boot-compatibility.md`)

`failsafe/failsafe.c` (`httpd` command, port 80, per-variant handler
registry) + `failsafe/fsdata/` (static pages, embedded by
`failsafe/makefsdata`) + `failsafe/modules/` (handlers) + `net/httpd.c`
(TCP/multipart), `net/dhcpd.c` (rescue-LAN DHCP), `net/telnetd.c`
(webterm backend). Entry paths: (a) `main_loop()` pre-autoboot check
(`do_httpd_check()`: 9008 mode / `failsafe` env / button held 3 s);
(b) release-build autoboot policy (`h3c_release_autoboot()`); (c) boot
failure fallback (`bootipq` failure → `httpd`). Recovery LAN:
`192.168.10.1/24`, serverip `192.168.10.2`, `eth1`, `ethrotate=no`.
**Port pitfall (verified):** the plain HW-B defconfig selects
`H3C_DEFAULT_WEB`, whose `autoboot_command()` branch sets `s = "httpd"`
unconditionally — a CR880x build from the defconfig alone, without
`CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y`, would sit in the web UI at every
power-on and never boot normally. Using `build-release.sh` (which forces
the symbol) avoids this; a raw `make` build does not.

## 10. Open questions (blockers for a real port, not answerable from source)

- **Q1 — CR880x SBL machid:** what does the stock CR880x SBL report via
  SMEM (item 425 / 137)? Needed for `build-release.sh`'s `machid` and the
  DTS `machid` property. (Single-DTB fallback softens a mismatch, but the
  build-time DTB extraction still requires the table machid to match.)
- **Q2 — CR880x GPIOs:** RESET button, WPS button (if any), system/power
  LED GPIOs, switch port count + PHY addresses, UART pins, QSPI NAND pins,
  switch-reset GPIO. Check hzyitc's ax3000 DTS first, hardware probing
  second. B/D values are candidates to verify, not CR880x facts.
- **Q3 — CR880x NAND chip:** JEDEC 2-byte ID, full model string as the
  QPIC driver reports it, raw spare bytes (64 vs 128), ECC mode the stock
  chain uses. Obtainable without hardware probing: the running system's
  `dmesg` NAND probe lines, or U-Boot `nand info` if a console is ever
  available. No catalog row can be written until Q3 is answered, and the
  chip must also exist in the QPIC descriptor table.
- **Q4 — CR880x SBL/TZ monitor ARMv8 support:** does the stock CR880x
  SBL/TrustZone answer the ARMv8-32 SCM probe (`is_scm_armv8()`)? Only
  provable by actually booting a 64-bit kernel (RAM initramfs first).
  Inferred risk low (IPQ5000 + QSDK-era TZ, same family as H3C HW-B/D),
  but not zero; failure mode is a hang at the handoff line, not a flash
  brick.
- **Q5 — CR880x SMEM rootfs extent offset:** the merged `rootfs`
  partition's flash offset (for the port's slot resolver — it must read
  it from SMEM at runtime, not hardcode it; the runtime read is the
  design, but the value is needed to sanity-check the first build).
- **Q6 — CR880x switch wiring:** QCA8337 port mapping (which PHYs are
  populated, WAN vs LAN assignment) for the DTS `switch_port_count` /
  `switch_phy_address` and the rescue LAN's `eth1` mapping.
