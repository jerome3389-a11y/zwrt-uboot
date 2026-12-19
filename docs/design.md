# ZWRT U-Boot design: simplest, safest

Base: FlyFish-go/IPQ50XX-Uboot (verified installs, dual-boot slots,
web recovery, partition backup, write ART/CDT/MIBIB).

## Taken from other U-Boot projects

- pepe2k/u-boot_mod: button-hold duration selects mode; partition
  backup download; netconsole; writable env from web.
- 0x5826 uboot-ipq60xx: JDCloud board support (now in base upstream).
- trigsoft: single-purpose web flash page, nothing else to break.

## Interface rules (simplest)

- One page. Three actions only: Flash firmware / Backup / Reboot.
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
