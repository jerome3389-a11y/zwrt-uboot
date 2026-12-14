# Q1–Q6 resolution — CR880x web U-Boot port

Status: Q2 and Q6 **resolved from source**. Q4 **locked**. Q5 **resolved by
computation** (runtime SMEM read still required as a sanity check).
Q1 **partial** (build can proceed on a placeholder + single-DTB fallback;
true value still needs device data). Q3 **partial** (QPIC model + ECC
resolved; chip JEDEC ID + model + spare size need the user's dmesg).

Sources used (all read, not inferred from memory):
- hzyitc/openwrt-redmi-ax3000, branch
  `ipq50xx-qsdk-kernel-5.4-openwrt-21.02-qsdk-11.5.05.841.1029`, commit
  `ab1f9ffa`, file `target/linux/ipq50xx/dts/ipq5000-ax3000.dts`
  (Redmi AX3000 / CR880x family, IPQ5000 + QCA8337).
- kuncy7 local clone (`~/workspace/projects/kuncy7-base-check`, pinned
  commit `13e8bc9`), file
  `target/linux/qualcommax/dts/ipq5018-cr8806.dts` (Xiaomi CR8806 M79).
- H3C tree (`h3c-nx30-uboot/u-boot-2016/`): `board/qca/arm/common/`
  (env.c, fdt_fixup.c, board_init.c), `board/qca/arm/ipq5018/ipq5018.c`,
  `drivers/net/ipq5018/ipq5018_gmac.c`, `drivers/mtd/nand/qpic_nand.c`,
  `failsafe/failsafe.c`, `failsafe/modules/sysinfo.c`,
  `arch/arm/dts/ipq5018-h3c_rt3000-b.dts`.

Convention: **verified** = read in a named source file (path quoted).
**Computed** = arithmetic from verified numbers. **Placeholder** = a
value carried over to let the build proceed, explicitly not a device
fact. Nothing below is invented; anything not in source is marked
unverified and given an exact command to obtain it.

---

## Q1 — SBL machid: RESOLVED 2026-11-03 (fw_printenv machid=8040000)

### What is verified

- Machid is a **runtime** value from the SBL, not a build-time constant.
  H3C `board/qca/arm/common/env.c:160-162`:
  `machid = smem_get_board_platform_type(); if (machid != 0)
  setenv_addr("machid", (void *)machid);`
  H3C `board/qca/arm/common/fdt_fixup.c:137-141`: same SMEM read,
  written into the DTB `machid` property. H3C
  `board/qca/arm/common/board_init.c:501-511` prints
  `machid: %x`, `CDT machid: %x`, `DTB machid: %lx (fallback)` — the
  control-DTS `machid` is the **fallback**, used only when SMEM yields
  nothing.
- No source tree contains the CR880x SBL machid: neither the hzyitc
  Linux tree nor the kuncy7 Linux tree carries a machid (Linux DTS
  files do not use machid), and the H3C tree only carries H3C values
  (HW-B/D DTS: `machid = <0x08040000>`).
- Consequence for the build: a **single-DTB build falls back to its
  one DTB on machid mismatch** (board_init.c fallback print), so the
  port can be built with a placeholder machid and still boot. What
  the placeholder gates is `build-release.sh`'s DTB extraction, which
  requires the table machid to equal the script's letter machid.

### Resolution

- DTS `machid = <0x08040000>` is now a CONFIRMED device fact, not a
  placeholder: the trigsoft U-Boot saved env (fw_printenv, 2026-11-03)
  reports `machid=8040000`. Set the `build-release.sh` X-letter machid
  to the same value, so extraction passes.
- The single-DTB fallback is now a safety net, not something the
  production build relies on.

### Stored trigsoft env findings (same fw_printenv, 2026-11-03) — read before copying anything into the port

- `model=CR8808` — the user's exact model is CR8808 (M79 A版), previously
  unstated. `wl_pa_type=xpa` — consistent with M79 under hzyitc's
  "non-epa ⇒ M79" default (epa ⇒ M81).
- `bootcmd=bootmiwifi` — trigsoft's custom boot command (not bootipq).
- `fdt_high=0x4A400000` — matches the H3C analysis exactly.
- `ethprime=eth1`, `ipaddr=192.168.10.1`, `serverip=192.168.10.100` —
  rescue LAN = eth1 confirmed from his own bootloader; his TFTP server
  for trigsoft is .100 (ported U-Boot default will be .2 unless changed).
- `telnet_en=1`, `uart_en=1` — Telnet-enable flag present, but
  user-confirmed 2026-11-03 ~18:58: the trigsoft web U-Boot has NO
  Telnet server (the flag is vestigial or gates something else).
  The no-case-opening console path is therefore CLOSED; the only
  console paths are serial (user declines to open the case) or the
  ported U-Boot's own webterm (after a successful flash).
- Stock U-Boot recovery (user, 2026-11-03): stock U-Boot has
  built-in commands and the official repair tool (TFTP-like) can
  unbrick — but that tool needs the STOCK U-Boot's recovery mode,
  which trigsoft replaced (reset+power now gives trigsoft web UI,
  not stock recovery). Inference, not tested: the stock tool does
  NOT work while trigsoft is installed. Trigsoft's CLI very likely
  still contains tftpboot/flash (its own guide uses tftpboot), but
  the CLI is unreachable without serial or Telnet.
- STALE DUAL-SLOT LEFTOVERS — DO NOT COPY INTO THE PORT: the stored
  `bootargs` says `ubi.mtd=rootfs_1` and stored `mtdparts` says a 36 MiB
  `fs` at 0x2e80000 — neither matches the current merged layout
  (116.5 MiB rootfs at 0xA80000, running cmdline `ubi.mtd=rootfs
  root=/dev/ubiblock0_1`). The stored env predates the merge; the
  running /proc/mtd + cmdline are authoritative, and the ported
  U-Boot must runtime-read SMEM as planned, never copy these values.
  The `flag_boot_*` / `flag_try_sys*` dual-slot flags are the same
  leftovers. (Device-key fields in the env exist; their values are
  not recorded here.)
- Q3's dmesg NAND lines are still pending (the user's second command
  was mistyped: `dd ... 2 dmesg | grep i nand` — the mtd10 dump is
  now redundant anyway since fw_printenv already reads mtd10).

---

## Q2 — CR880x GPIOs: RESOLVED from source

Two independent DTS files for this device family agree on **every**
GPIO below. Either file alone would suffice; the agreement removes
doubt. (hzyitc = `ipq5000-ax3000.dts`; kuncy7 = `ipq5018-cr8806.dts`.)

| Signal | GPIO | Active | hzyitc evidence | kuncy7 evidence |
|---|---|---|---|---|
| RESET button | 25 | low | `button_reset` pins `gpio25`, bias-pull-up; `gpios = <&tlmm 25 GPIO_ACTIVE_LOW>` | `reset-button` `gpios = <&tlmm 25 GPIO_ACTIVE_LOW>` |
| WPS / mesh button | 23 | low | `button_mesh` pins `gpio23`; `gpios = <&tlmm 23 GPIO_ACTIVE_LOW>` | `mesh-button` `gpios = <&tlmm 23 GPIO_ACTIVE_LOW>` |
| System LED blue | 19 | high | `led_system_blue` pins `gpio19`; `gpio = <&tlmm 19 GPIO_ACTIVE_HIGH>` | `led_system_blue` `gpios = <&tlmm 19 GPIO_ACTIVE_HIGH>` |
| System LED yellow | 17 | high | `led_system_yellow` pins `gpio17`; `gpio = <&tlmm 17 GPIO_ACTIVE_HIGH>` | `led_system_yellow` `gpios = <&tlmm 17 GPIO_ACTIVE_HIGH>` |
| Internet LED blue | 22 | high | `led_internet_blue` pins `gpio22`; `gpio = <&tlmm 22 GPIO_ACTIVE_HIGH>` | `led_internet_blue` `gpios = <&tlmm 22 GPIO_ACTIVE_HIGH>` |
| Internet LED yellow | 20 | high | `led_internet_yellow` pins `gpio20`; `gpio = <&tlmm 20 GPIO_ACTIVE_HIGH>` | `led_internet_yellow` `gpios = <&tlmm 20 GPIO_ACTIVE_HIGH>` |
| UART RX | 28 | — | `blsp_uart0_pins`: `gpio28` (RX), function `blsp0_uart1` | `serial_0_pins`: `gpio28`, `gpio29`, function `blsp0_uart1` |
| UART TX | 29 | — | `blsp_uart0_pins`: `gpio29` (TX) | same as above |
| QSPI CLK | 9 | — | `qspi_nand_pins` clock `gpio9`, `qspi_clk` | `qpic_pins` clock-pins `gpio9`, `qspi_clk` |
| QSPI CS | 8 | — | `qspi_nand_pins` cs `gpio8`, `qspi_cs` | `qpic_pins` cs-pins `gpio8`, `qspi_cs` |
| QSPI DAT0–3 | 7, 6, 5, 4 | — | `qspi_nand_pins` data `gpio7, gpio6, gpio5, gpio4`, `qspi_data` | `qpic_pins` data-pins `gpio4, gpio5, gpio6, gpio7`, `qspi_data` |
| MDIO MDC | 36 | — | `mdio1_pins` mdc `gpio36`, `mdc` | `mdio1_pins` mdc-pins `gpio36`, `mdc` |
| MDIO MDIO | 37 | — | `mdio1_pins` mdio `gpio37`, `mdio` | `mdio1_pins` mdio-pins `gpio37`, `mdio` |
| Switch reset | 26 | low | `ess-switch1@1` `reset_gpio = <26>`; `phy-reset-gpio = <&tlmm 26 0>` | `mdio1` `reset-gpios = <&tlmm 26 GPIO_ACTIVE_LOW>` |
| WCSS (radio) reset | 27 | — | `q6v5_wcss` boot-args: `reset GPIO: 27` | `q6v5_wcss` boot-args: `reset GPIO: 27` |

Consequences for the skeleton DTS (applied in `cr880x-board/`):
- Keys: RESET 34 → **25**, WPS 38 → **23** (both active-low, pull-up,
  OE disable — structure kept, numbers replaced).
- LEDs: H3C values (green 24 / red 23 / aux 19 / 17) are **replaced**
  by the CR880x 4-LED scheme (system blue 19, system yellow 17,
  internet blue 22, internet yellow 20, all active-high). Note: no C
  consumer of the DTS leds node was found in the H3C tree and
  CONFIG_LED is unset in the B/D defconfigs, so LED GPIOs are
  DTS-declared pin data only here; the `out` values are low-stakes
  (system blue kept `out` HIGH, matching kuncy7's `default-state
  "on"`; the others LOW).
- Console: the H3C mux nodes (`blsp0_mux_uart_rx/tx`, GPIO 20/21)
  have **no CR880x counterpart** in either DTS and are **dropped**;
  UART is GPIO 28/29 only.
- QSPI node: **copied verbatim** (DAT 4–7, CS 8, CLK 9, func 2) —
  identical in all three trees (H3C HW-B, hzyitc, kuncy7).
- `ext_mdio_gpio = <36 37>` and `switch_gpio = <26>`: **verified**,
  kept (all three trees agree).
- `mac_pwr = <0xaa545>`: **still TODO** — an H3C-specific GMAC power
  value with no counterpart in either Linux DTS. The driver default
  or a build-time check must settle it; it is not a boot-critical
  GPIO.

Nothing in Q2 remains unverified for the listed signals. (If the
CR880x has additional LEDs/buttons beyond these, they are not in
either family DTS and are out of scope for the port.)

---

## Q3 — NAND: RESOLVED 2026-11-03 (dmesg probe lines, full boot log)

### Verified from source

- Controller: QPIC, SPI NAND. kuncy7 `&qpic_nand`: `nand@0`
  `compatible = "spi-nand"`, `nand-ecc-engine = <&qpic_nand>`.
- Geometry: page 2048, erase block 128 KiB (kuncy7 node; H3C QPIC
  table: every entry `page_size = 2048`, `erase_blk_size =
  0x00020000`; running system `/proc/mtd` erasesize `0x20000`
  throughout). Total 128 MiB.
- **Stock-chain APPSBL ECC = 8-bit, step 512** — kuncy7
  `ipq5018-cr8806.dts`, `&qpic_nand`, `nand@0`, comment verbatim:
  "The stock U-Boot uses 8-bit ECC. Without this the driver picks
  4-bit from the chip requirements and every codeword read is
  misaligned (corrupted caldata, UBI read errors)."
  The CR880x port row **must use 8-bit ECC** to match the stock
  chain, even where the H3C QPIC table lists a lower chip
  requirement (see below).
- H3C QPIC table (`drivers/mtd/nand/qpic_nand.c`) already covers the
  Winbond SPI NAND family, including `W25N01GWZEIG`:
  id `{0xef, 0xba, 0x21}`, page 2048, erase 128 KiB, 64 pages/block,
  1024 blocks, **spare 64**, density `0x08000000` (128 MiB),
  table ECC 4-bit. (The table ECC is the chip's minimum
  requirement; the stock chain's configured ECC is 8-bit — these are
  different quantities. Do not copy the table's 4-bit into the
  CR880x row.)

### Still missing + exact SSH command (user must run)

- RESOLVED 2026-11-03 from the user's full dmesg (HZYITC 5.4 boot):
  `nand: device found, Manufacturer ID: 0xc8, Chip ID: 0x11` /
  `nand: ESMT F50D1G41LB(2M) SPI NAND 1G 1.8V` /
  `nand: 128 MiB, SLC, erase size: 128 KiB, page size: 2048, OOB
  size: 64` / `qcom-nandc 79b0000.qpic-nand: ... ecc_bch ...
  cw_size 528 cw_data 516 strength 4 parity_bytes 12 steps 4`.
  So the chip is **ESMT F50D1G41LB (1 Gbit = 128 MiB, 1.8 V, SLC)** —
  NOT the H3C table's Winbond W25N01GWZEIG; the CR880x catalog row
  is a NEW row for this ESMT part. Spare = **64** (OOB size 64),
  resolving the 64-vs-128 question. Page 2048, erase 128 KiB
  confirmed. The kernel driver's ECC here is strength 4 BCH — that
  is the KERNEL driver's configuration, a different layer from the
  U-Boot stock chain's 8-bit (above); the port's U-Boot QPIC row
  must still use **8-bit** to match the stock chain.
- Benign: `Serial training partition not found` / `failed to enable
  serial training` — the QCOM controller falls back to default
  timing; the system works fine without it.
- Kernel-side corroboration of the merged table: `19
  fixed-partitions partitions found on MTD device qcom_nand.0`, and
  UBI: `ubi0: attaching mtd18`, `attached mtd18 (name "rootfs",
  size 116 MiB)`, `PEB size: 131072, LEB size: 126976`, `good PEBs:
  932, bad PEBs: 0`, `available PEBs: 0`, `block ubiblock0_1:
  created from ubi0:1(rootfs)`, UBIFS mounted `ubi0:2` name
  `rootfs_data` (FS 810 LEBs usable). So vol2 = rootfs_data is now
  CONFIRMED (not presumed), and flash health is excellent
  (`max/mean erase counter: 1/0` — nearly new flash).
- Full CR880x NAND catalog row: QPIC, ESMT F50D1G41LB, Mfr 0xc8 /
  Chip 0x11, page 2048, erase 128 KiB, spare 64, 128 MiB, U-Boot ECC
  8-bit step 512. (Full 3-byte JEDEC sequence not printed by this
  kernel; the two ID bytes + model string above are sufficient to
  key the row — confirm against the U-Boot spi-nand ID table at
  build time, do not invent a third byte.)

---

## Q4 — Identifiers: LOCKED (confirmed, with two corrections)

| Identifier | Verdict | Reason |
|---|---|---|
| Defconfig `ipq5018_cr880x_defconfig` | KEEP | H3C convention: HW-B (an IPQ5000 board) is `ipq5018_h3c_rt3000_b_defconfig`. The `ipq5018_` prefix is a software family name, not the SoC. |
| DTS `ipq5018-cr880x.dts` | KEEP | Same convention (`ipq5018-h3c_rt3000-b.dts` for IPQ5000 HW-B). |
| Kconfig `CONFIG_TARGET_IPQ5018_CR880X` | KEEP | Mirrors `CONFIG_TARGET_IPQ5018_H3C_RT3000_B`. |
| `build-release.sh` letter `X` | KEEP | A/B/C/D are taken; X is free and has no conflict. |
| DTS `machid = <0x08040000>` | KEEP AS PLACEHOLDER | H3C B/D value. True SBL machid unknown (Q1). Single-DTB fallback covers runtime; the X-letter machid must equal this value for `build-release.sh` extraction. |
| `host_name = "CR880X"`, `model = "Xiaomi CR880X (M79)"`, `compatible = "xiaomi,cr880x"` | KEEP | Distinct from every H3C string — required for the re-keyed U-Boot install gate. |
| `h3c,board-family = "CR880X"` | KEEP (property name must stay) | `failsafe/modules/sysinfo.c:163` reads the property **by the name** `h3c,board-family` for the display JSON (identity_source "build_configuration"). Renaming the property would break the read. The VALUE "CR880X" is fine: it is display data plus install-gate input, and the gate will be re-keyed to accept it. (The HW-D-only gate in `lib/nx30_d_uboot.c:547` that checks family == "HW-D" is D-specific code, not applicable to the CR880x build.) |
| `config_name = "config@mp02.1"` | KEEP | Matches the target kernel FIT config (verified in the Build #6 FIT inspection). |
| Aliases `console = "/serial@78AF000"`, `nand = "/nand-controller@79B0000"` | KEEP | SoC-standard addresses, same as H3C B/D. |
| `gmac1_cfg` base `0x39C00000`, `phy_address = <7>` | KEEP (verified) | hzyitc `mac0` reg `0x39C00000`, mdio0 phy addr 7 (GE Phy). |
| `gmac2_cfg` base `0x39D00000` | KEEP (verified) | hzyitc `mac1` reg `0x39D00000` (SGMII). |
| `mac_pwr = <0xaa545>` | TODO (unchanged) | H3C-specific GMAC power value; no CR880x counterpart in either Linux DTS. Driver default or build-time check. Not boot-critical. |

---

## Q5 — SMEM rootfs extent offset: RESOLVED BY COMPUTATION

Partitions in `/proc/mtd` order, sizes from the running system,
contiguity assumption (no gaps between partitions; every size is a
128 KiB multiple and erasesize is 128 KiB throughout):

| mtd | name | size | computed offset |
|---|---|---|---|
| mtd0 | 0:SBL1 | 0x80000 | 0x000000 |
| mtd1 | 0:MIBIB | 0x80000 | 0x080000 |
| mtd2 | 0:BOOTCONFIG | 0x40000 | 0x100000 |
| mtd3 | 0:BOOTCONFIG1 | 0x40000 | 0x140000 |
| mtd4 | 0:QSEE | 0x100000 | 0x180000 |
| mtd5 | 0:QSEE_1 | 0x100000 | 0x280000 |
| mtd6 | 0:DEVCFG | 0x40000 | 0x380000 |
| mtd7 | 0:DEVCFG_1 | 0x40000 | 0x3C0000 |
| mtd8 | 0:CDT | 0x40000 | 0x400000 |
| mtd9 | 0:CDT_1 | 0x40000 | 0x440000 |
| mtd10 | 0:APPSBLENV | 0x80000 | 0x480000 |
| mtd11 | 0:APPSBL | 0x140000 | 0x500000 |
| mtd12 | 0:APPSBL_1 | 0x140000 | 0x640000 |
| mtd13 | 0:ART | 0x100000 | 0x780000 |
| mtd14 | 0:TRAINING | 0x80000 | 0x880000 |
| mtd15 | bdata | 0x80000 | 0x900000 |
| mtd16 | crash | 0x80000 | 0x980000 |
| mtd17 | crash_log | 0x80000 | 0xA00000 |
| mtd18 | rootfs | 0x7480000 | **0xA80000** |

- **mtd18 `rootfs` offset = 0xA80000 (10.5 MiB)** — confirms the
  expected value. Check: pre-mtd18 total = 7×0.5 + 6×0.25 + 3×1 +
  2×1.25 = 3.5 + 1.5 + 3 + 2.5 = 10.5 MiB. All offsets are
  128 KiB-aligned.
- mtd18 end = 0xA80000 + 0x7480000 = 0x7F00000 (127 MiB), leaving a
  **1 MiB trailing gap** to the 128 MiB flash top (0x8000000) —
  unaccounted (likely a reserved/BBM area or a trailing SMEM entry
  not exposed to Linux). Noted, not explained away.
- The ported U-Boot's CR880x layout mode must **runtime-read SMEM**
  for the rootfs extent; this computed value is the sanity check,
  not a hardcode (if SMEM disagrees, SMEM wins and the layout mode
  refuses rather than guessing).

---

## Q6 — QCA8337 port mapping + rescue-LAN eth1: RESOLVED

kuncy7 `ipq5018-cr8806.dts` (`switch1: ethernet-switch@17`,
compatible `qca,qca8337`) and hzyitc `ipq5000-ax3000.dts`
(`ess-switch1@1`, compatible `qcom,ess-switch-qca83xx`) agree
exactly. hzyitc bitmaps confirm the grouping:
`switch_cpu_bmp = <0x60>` (ports 5, 6),
`switch_lan_bmp = <0x0e>` (ports 1, 2, 3),
`switch_wan_bmp = <0x10>` (port 4).

| Switch port | PHY | Label | CPU link |
|---|---|---|---|
| 0 | SerDes | CPU (SGMII) | GMAC1 (0x39D00000) |
| 1 | 0 | LAN1 | — |
| 2 | 1 | LAN2 | — |
| 3 | 2 | LAN3 | — |
| 4 | 3 | WAN | — |
| 5 | 4 | CPU (GMII) | GMAC0 (0x39C00000, GE Phy, mdio0 phy addr 7) |

Source quotes (kuncy7): `// QCA8337 Phy0 -> LAN1` (reg 0),
`// QCA8337 Phy1 -> LAN2` (reg 1), `// QCA8337 Phy2 -> LAN3`
(reg 2), `// QCA8337 Phy3 -> WAN` (reg 3),
`// QCA8337 Phy4 -> IPQ5018 GE Phy` (reg 4); switch ports:
`ethernet-port@0` SGMII `ethernet = <&gmac1>`,
`ethernet-port@1` label `lan1`, `@2` `lan2`, `@3` `lan3`,
`@4` label `wan`, `@5` GMII `ethernet = <&gmac0>`.
hzyitc: `port@1` phy 0 → LAN1, `port@2` phy 1 → LAN2,
`port@3` phy 2 → LAN3, `port@4` phy 3 → WAN, `port@5` phy 4 →
IPQ5000 GE Phy, `port@6` SGMII → MAC1; `reset_gpio = <26>`;
`mac0` reg `0x39C00000`, `mac1` reg `0x39D00000`.

**U-Boot switch config for CR880x (corrects the H3C values):**
- `switch_port_count = <4>`, `switch_phy_address = <0 1 2 3>`.
  H3C's `<3>` / `<1 2 3>` reflects H3C wiring (their comment:
  "OEM MDIO reg 0x11: links on PHY1/2/3; PHY0/4 disconnected") and
  is **not** applicable: on CR880x all four external PHYs (0–3)
  are populated. The driver loops `port < switch_port_count` over
  the array for PHY powerdown/config/advertise/reset
  (`QCA8337_switch_init` in `drivers/net/ipq5018/ipq5018_gmac.c`)
  and for the link-up check, so listing all populated PHYs is
  correct; PHY4 (GE CPU link) is not a switch external port and
  stays out of the array.
- `switch_gpio = <26>` (verified, all three trees agree).
- `s17c_switch_enable = <1>` (kept).

**Rescue-LAN eth1 mapping:**
- U-Boot names GMAC devices `eth0`, `eth1`, … in `gmac_cfg` order
  (`drivers/net/ipq5018/ipq5018_gmac.c:1031`:
  `snprintf(dev[i]->name, …, "eth%d", i)`). With the H3C unit
  order kept (`gmac1_cfg` unit 0 base 0x39C00000,
  `gmac2_cfg` unit 1 base 0x39D00000): **eth0 = GMAC0 (GE-PHY
  path), eth1 = GMAC1 (SGMII path)**.
- Failsafe selects eth1 as LAN (`failsafe/failsafe.c:137`:
  "eth0 is the SoC GE PHY (WAN) and eth1 the LAN switch";
  `:148-149`: if `eth_get_dev_by_name("eth1")` → `ethact =
  "eth1"`).
- Therefore on CR880x: **rescue LAN = eth1 = GMAC1 (0x39D00000,
  SGMII) → QCA8337 CPU port 6 → LAN ports 1–3 (PHY 0–2)**.
  The rescue PC must plug into a **LAN port (LAN1–3), not WAN**.
  (The failsafe comment's "eth0 = WAN" reflects H3C wiring; on
  CR880x the WAN port is switch port 4, and rescue still uses
  eth1/LAN regardless.)

---

## What is now build-blocking vs resolved

**Resolved (no longer blocking):** Q2 (all GPIOs), Q6 (switch mapping
+ rescue eth1), Q4 (identifiers locked), Q5 (offset computed;
runtime SMEM read remains as a sanity check, not a blocker).

**Partial (build can proceed, verification still owed):**
- Q1: placeholder machid + single-DTB fallback unblock the build;
  true SBL machid still needs the SSH env dump (or a serial boot
  log later).
- Q3: QPIC model + 8-bit ECC resolved; the NAND catalog row still
  needs the chip JEDEC ID / model / spare from the user's dmesg.
  The row must use 8-bit ECC (stock chain), not the H3C table's
  4-bit.

**Still blocking a first flash (not the build):** the one-slot
fallback remains unverified (see 05-build-plan.md), and the
AArch64 monitor handoff remains unprovable from source (RAM
initramfs test first). Neither is a Q1–Q6 item, but neither is
closed by this document.

**Exact SSH commands still needed from the user (running HZYITC system):**
1. `fw_printenv machid` (if `fw_printenv` exists; may be empty).
2. `dd if=/dev/mtd10 bs=1k count=512 2>/dev/null | strings | grep -i machid`
3. `dmesg | grep -i nand` (full NAND probe lines: manufacturer,
   device ID bytes, page / spare / ECC).

---

## Stock layout reference (user-provided stock /proc/mtd, 2026-11-03) — merge mechanics PROVEN

The user supplied the stock (pre-merge) partition table. It confirms and
refines the merged-layout analysis:

- mtd0–mtd17 are IDENTICAL to the current merged table (SBL1, MIBIB,
  BOOTCONFIG x2, QSEE x2, DEVCFG x2, CDT x2, APPSBLENV, APPSBL x2,
  ART, TRAINING, bdata, crash, crash_log). The merge touched NOTHING
  in the bootloader area — APPSBL slots, ART, bdata all unchanged.
- Stock firmware area: mtd18 `rootfs` 36 MiB (0x2400000), mtd19
  `rootfs_1` 36 MiB, mtd20 `overlay` 31 MiB (0x1f00000), mtd21 `data`
  13.5 MiB (0xd80000). Total 36+36+31+13.5 = **116.5 MiB — exactly the
  current merged rootfs size (0x7480000)**. So trigsoft's web flash
  replaced precisely mtd18–mtd21 with ONE 116.5 MiB partition. The
  merge is now arithmetic fact, not inference.
- Stock mtd18 also starts at 0xA80000 (10.5 MiB, same sum of mtd0–17).
  Q5's offset 0xA80000 is therefore confirmed for BOTH layouts.
- Both layouts end at 127 MiB of the 128 MiB flash (1 MiB trailing
  gap, unchanged by the merge).
- The stored env's `mtdparts ... 0x2400000@0x2e80000 (fs)` is now
  explained, not just "stale": 0x2e80000 = 46.5 MiB = 10.5 + 36 =
  mtd19 `rootfs_1` — the env was saved with slot 1 active
  (`flag_boot_rootfs=1`). It is the stock dual-slot env, made obsolete
  by the merge. Conclusion unchanged: the port must NOT copy stored
  bootargs/mtdparts; runtime SMEM read is the only correct source.
- Stock mtd22–mtd25 (`kernel`, `ubi_rootfs`, `rootfs_data`,
  `data_ignor_reset`) carry erasesize 0x1f000 (126,976 B = UBI LEB
  size): these are UBI volumes exposed as MTD devices (gluebi), which
  is why stock bootargs says `root=mtd:ubi_rootfs`. The 6.18 FIT's
  `root=/dev/ubiblock0_1` is a different naming for the same idea;
  the two must agree at first RAM boot (already in the test plan).
- Port consequence: the CR880x layout mode in `rt3_layout_read()` is
  now exactly specified — ONE rootfs extent at 0xA80000, size
  0x7480000, replacing stock's rootfs/rootfs_1/overlay/data. No other
  layout knowledge is needed.
