# ZWRT U-Boot design: simplest, safest

Base: FlyFish-go/IPQ50XX-Uboot (verified installs, dual-boot slots,
web recovery, partition backup, write ART/CDT/MIBIB).

## Taken from other U-Boot projects

- pepe2k/u-boot_mod: partition backup download; netconsole; writable
  env from web. (Button-hold duration mode select: rejected by roy
  2026-12-19.)
- 0x5826 uboot-ipq60xx: JDCloud board support (now in base upstream).
- trigsoft: single-purpose web flash page, nothing else to break.

## Interface rules (simplest)

- Fewest features possible; only key functions stay (roy, 2026-12-19).
  A feature that is not needed to flash, back up, recover, or reboot
  does not ship.

- One page. Four actions only: Flash (any partition) / Backup /
  Clear config / Reboot.
- No menus, no settings pages, no JavaScript frameworks.
- Every action states what it writes, to which partition, before it runs.

## Safety rules (safest)

- Full partition access stays: read/write any partition including
  ART/CDT/MIBIB from the web page. Safety means a mistake does not
  brick the device, not that functions are removed.
- Upload is verified before writing: size against partition, magic/
  format check, SHA256 shown; mismatch refuses.
- Dual slots: flashing writes the inactive slot; the running system
  stays bootable until the new one boots once.
- Backup first: the page offers a full-flash backup download before
  any write, and warns when skipped.
- No silent fallback: a failed write reports the exact step and leaves
  the previous slot selected.
- The recovery page itself must always be reachable: button-hold at
  power-on enters it regardless of firmware state, and a bad firmware
  flash never takes the bootloader down with it.

## Boards

CR8806/CR8808/CR8809 (M79A verified upstream; M81 unverified),
JDCloud RE-SS-01 / RE-CS-02, Xiaomi AX3600. CR881x B-version: no
support anywhere yet, not started.

## Failure modes: every case must end recoverable

Transfer:
- Network drop mid-upload: partial image never written; upload goes to
  RAM first, write starts only after full receipt + checksum match.
- Browser closed / refreshed mid-write: write continues in U-Boot or
  aborts cleanly; page state is not the source of truth, status is
  queryable after reconnect.
- Wrong file (other board, other partition, truncated, vendor package):
  magic/model/size checks refuse before any erase.
- File larger than partition: refuse, never truncate-write.

Storage:
- Bad NAND block during write: skip/replace per ECC, verify by readback;
  readback mismatch marks the slot bad and keeps the old slot selected.
- Power loss mid-erase/write: inactive slot is sacrificial; boot
  selection only flips after a fully verified write.
- ECC mismatch (4-bit vs 8-bit boards): detect from flash, refuse a
  mismatched image instead of writing unreadable data.
- Worn flash / grown bad blocks: report count, still boot recovery.

Boot:
- New firmware does not boot: watchdog/boot counter falls back to the
  previous slot or the recovery page, no TTL needed.
- Corrupt env: defaults load, recovery page still reachable.
- Both slots bad: button-hold recovery page still runs from U-Boot;
  only a corrupted U-Boot itself needs TTL/programmer, so U-Boot
  self-update writes the inactive APPSBL slot and verifies first.

Web UI:
- Page bug / JS error: plain HTML form fallback, no JS required for
  flash/backup/reboot.
- Double submit / double click: single-flight lock, second request
  returns current status.
- Stale page after reboot: status endpoint answers with real state,
  not cached success.
- Wrong IP / DHCP conflict: fixed recovery address, documented.

User error:
- Flashing ART from another unit: allowed (full access), but the page
  shows source size/hash and warns calibration data is per-unit.
- Erasing the wrong partition: name + size + current content type shown
  before erase; backup offered first.

## Implementation stage

This document is the design contract. Format/magic/checksum/ECC/slot
implementation specifics, the plain-HTML fallback, the status endpoint
contract, and per-board partition/APPSBL/button/recovery parameters are
filled in boards/*/board.json and code as each board is implemented; no flash
claim is made for a board until its row is complete and device-verified.

## Web UI implementation plan

Upstream rescue page lives in u-boot-2016/board/qca/arm/common/failsafe.c.
ZWRT change method: patch overlay applied at build time on the pinned
upstream commit (no fork), so upstream updates stay a pin bump plus
patch re-check. Page becomes four actions (flash with target-partition
select, backup, reboot), plain HTML forms, no JS required.
