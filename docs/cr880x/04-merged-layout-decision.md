# CR880x web U-Boot port — merged-layout decision

## Decision: KEEP the current merged layout. No MIBIB change.

The device's partition table stays exactly as it is today: a single
firmware partition, mtd18 `rootfs`, `0x07480000` bytes (116.5 MiB),
erase size 128 KiB throughout, total flash ~128 MiB, with UBI volumes
inside it in the order `kernel` / `rootfs` / `rootfs_data`. The ported
U-Boot's job is to **read and boot from this layout**, not to rewrite
it. MIBIB is touched by nothing in the port — not by the build, not by
the boot path, and not by the rescue page (the MIBIB/ptable web write
handlers are disabled; see below).

### Why keeping it is right

1. **The device already works on it.** The merged layout is the
   running, proven state (HZYITC 5.4 boots from it today). The merge
   came from trigsoft's web-UI UBI-flash operation itself (its web flash
   rewrites the partition table to merged **and** writes the image, a
   bundled layout+image operation) — it was not a manual MIBIB flash
   and it is not something to repeat or undo.
2. **MIBIB changes are the highest-risk operation on this board.**
   MIBIB is the bootloader's own partition table; a bad MIBIB write
   breaks every bootloader lookup at once (including the web recovery
   entry that is the safety net). Changing it buys nothing: the merged
   `rootfs` partition (116.5 MiB) is already big enough for the 6.18
   image (19.4 MiB sysupgrade / 20.3 MiB factory.ubi), and the only
   sizing problem is **inside** it (the existing UBI volumes
   `kernel` 3.3 MiB + `rootfs` 7.1 MiB are too small for the 6.18
   image — a volume-allocation problem, not a partition-table problem).
3. **Partition table and UBI volumes are two different layers.**
   MIBIB (flash-level, bootloader-owned) vs UBI volumes (inside one
   partition, Linux-owned). The SSH/in-place update path and the
   initramfs path both operate at the volume layer only. Conflating
   them was an earlier error in this project's reasoning; it is
   corrected here and must not recur.
4. **The ported U-Boot does not need a dual-slot layout to be useful.**
   Its value is: a source-buildable web rescue with backup, initramfs
   boot, and a correct FIT handoff — all of which work on a single
   extent. Dual-slot/BOOTCONFIG logic is kept inert; introducing a
   second firmware slot is a separate MIBIB project, to be considered
   only after the merged-layout port is proven.

### What the port must change instead (the layout work)

The H3C layout module (`lib/rt3000_b_layout.c`,
`include/rt3000_b_layout.h`) is hardcoded to H3C geometry (verified):

```c
RT3_ROOTFS_OFFSET 0x00900000
RT3_DUAL_SIZE     0x02800000   /* 40 MiB */
RT3_SINGLE_SIZE   0x05000000   /* 80 MiB */
```

Dual = `rootfs` + `rootfs_1`, 40 MiB each; single = one 80 MiB `rootfs`;
anything else → `RT3_LAYOUT_UNSUPPORTED` → boot **and** firmware-write
both refuse. The CR880x merged partition (116.5 MiB single `rootfs`)
matches neither shape, so the port needs a **CR880x layout mode**:

- Accept **one `rootfs` extent of 116.5 MiB** (0x07480000 bytes) at the
  CR880x SMEM offset (Q5 — read from SMEM at runtime, see below).
- **Keep the refuse-anything-else posture**: validate name + geometry
  (2048-byte page, 128 KiB PEB, PEB-aligned offset/size) and refuse on
  mismatch. The page/PEB geometry already matches the CR880x SPI NAND,
  so no change is needed there.
- Apply the mode consistently in three places: the boot-slot resolver
  (`rt3000b_prepare_boot_slot()` or its CR880x equivalent), the
  firmware-write path (`fw_target_geometry()` + the write-time layout
  re-validation), and the slots page (which, for a single extent,
  shows one slot and no BOOTCONFIG selector).
- Dual-slot/BOOTCONFIG logic stays inert: with one extent there is no
  selector to read and no second slot to boot. The web UI's
  `/boot/default` endpoint (BOOTCONFIG rewrite) has nothing to persist
  on this layout and must not be offered as if it did.

### How the ported U-Boot's bootcmd loads the kernel (merged layout)

The mechanism is the H3C NAND branch of `do_boot_unsignedimg()`,
verbatim, with `sfi->rootfs.offset/size` supplied by the CR880x layout
mode (read from SMEM at runtime) instead of by `rt3_layout`. The
kernel is **not** located by raw NAND offset and **not** by an MTD
partition name passed to Linux — it is located as a **UBI volume**
named `kernel` (first volume, per the running device's volume order)
inside the merged `rootfs` extent:

```
setenv mtdids nand0=nand0
setenv mtdparts mtdparts=nand0:0x<size>@0x<offset>(fs),${msmparts}
ubi part fs
ubi read 0x44000000 kernel
bootm 0x44000000#config@mp02.1
```

with `fdt_high` set to `0x4A400000` before `bootm` (as `do_bootipq()`
does), and bootargs composed (mirroring the H3C `fsbootargs` pattern,
but for the CR880x volume order kernel=0 / rootfs=1 / rootfs_data=2):

```
console=ttyMSM0,115200n8 ubi.mtd=rootfs root=/dev/ubiblock0_1 rootfstype=squashfs
```

Notes:

- **Placeholders, not values:** `<size>` and `<offset>` in the literal
  command above must be filled from the CR880x device's own SMEM table
  (the port's slot resolver reads them at runtime, exactly as
  `rt3000b_prepare_boot_slot()` does for H3C). Hardcoding a flash
  offset in bootcmd is fragile and is **not** the final form; the
  literal command is the manual/CLI equivalent for testing. The size
  (116.5 MiB = `0x07480000`) is known from the running device's map;
  the flash offset is not asserted here (Q5).
- **`root=/dev/ubiblock0_1` is the one bootarg to verify against the
  actual 6.18 image at first RAM boot:** it follows from the stated
  volume order (kernel 0, rootfs 1) and matches the running HZYITC
  device's own cmdline pattern (`ubi.mtd=rootfs
  root=/dev/ubiblock0_1`), but the 6.18 FIT's own `append-bootargs`
  property (consumed by `update_bootargs()`) may already carry a root
  spec — if so, the FIT's value and this one must agree, not stack.
- **Keep load-bearing symbols:** `CONFIG_DISABLE_SIGNED_BOOT` set
  (unsigned FIT path) and `CONFIG_DISABLE_KERNEL64` **unset** (AArch64
  handoff compiled in) — see `03-boot-compatibility.md` §3–§4.
- **Keep the release policy:** `CONFIG_H3C_RELEASE_SYSTEM_DEFAULT=y`
  (RESET → recovery, failure → recovery, 3 s UART break) and the fixed
  recovery LAN (192.168.10.1; the LAN port mapping must be re-verified
  for the CR880x switch wiring — H3C uses `eth1`).
- **Disable MIBIB/ptable web writes:** the MIBIB write kind and the
  `ptable_write_supported` advertisement go away; the MIBIB read path
  stays. The already-merged table is the write target's container;
  only UBI volumes inside `rootfs` are ever rewritten.

### Test order (from the layout decision outward)

1. **RAM-boot the 6.18 initramfs FIT** via the rescue page (≤ 32 MiB;
   Build #6 `initramfs.itb` is 19,347,884 B — fits) or via
   `tftpboot 0x44000000 initramfs.itb` + `bootm 0x44000000#config@mp02.1`.
   This proves the monitor handoff with **zero flash writes**.
2. Only then, flash a UBI image into the merged `rootfs` extent's
   volumes — growing `kernel`/`rootfs` volumes as needed (the existing
   3.3/7.1 MiB volumes are too small for the 6.18 image; this is a
   volume-allocation problem, solved by the initramfs whole-disk
   `ubiformat` route or by the SSH resize dance, not by a bootcmd
   change).
3. Boot from flash with the command above.

### What is NOT decided here

- Whether a second firmware slot is ever introduced (deferred; would
  be a MIBIB project with its own risk analysis, not part of this
  port).
- The CR880x SMEM `rootfs` extent offset (Q5 — runtime-read, but the
  value is needed to sanity-check the first build).
- The 6.18 FIT's `append-bootargs` root spec (verify at first RAM
  boot, see above).
