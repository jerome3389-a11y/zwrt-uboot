# Board specifics

Status marks: [verified] upstream or device, [unverified] not yet.

## Xiaomi/小米 CR8806/CR8808/CR8809 (M79A)
- SoC IPQ5018, 256 MiB RAM, 128 MiB SPI NAND (ESMT F50D1G41LB, 4-bit ECC) [verified upstream]
- CDT board ID 0x8040000 (AP-MP02.1), machid 0x8040000 [verified upstream]
- Dual system via Xiaomi env vars (flag_boot_rootfs), BOOTCONFIG slot 0 [verified upstream]
- Install: TTL 1.8V, prompt IPQ5018#, rescue page 192.168.1.1 via httpd [verified upstream]
- RESET GPIO25, MESH GPIO23, LEDs GPIO17/19/20/22 [verified upstream DTS]
- M81 variant: same DTS upstream, not device-verified [unverified]

## JDCloud/京东云 AX1800 亚瑟 RE-SS-01
- SoC IPQ6000, 512 MiB RAM, 1 GiB eMMC [verified]
- Upstream target jdcloud_re-ss-01, build verified 2026-12-19
- Install/flash path in this project: [unverified]
- Upstream has no device page for this board (checked 2026-12-19): build target only, install unverified upstream

## JDCloud/京东云 AX6600 雅典娜 RE-CS-02
- SoC IPQ6010, 1/2/4 GiB variants [unverified per variant]
- Upstream target jdcloud_re-cs-02
- Upstream has no device page for this board (checked 2026-12-19): build target only

## Xiaomi/小米 AX3600
- SoC IPQ8071A, 512 MiB RAM, no USB [verified]
- Upstream target xiaomi_ax3600; stock U-Boot kept in firmware project
- Upstream has no device page for this board (checked 2026-12-19): build target only

## Not yet specified (must fill before any flash claim)
- Per-board partition table: names, offsets, sizes, ART/CDT/MIBIB
- APPSBL slot layout and SBL fallback behavior per board
- Button GPIO and hold timing per board
- Recovery address per board (CR8806: 192.168.1.1; others TBD)
- Backup format: logical partitions plus manifest with SHA256 per partition
