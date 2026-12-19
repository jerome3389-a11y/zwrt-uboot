# ZWRT U-Boot

Web U-Boot for ZWRT-supported routers: web recovery, dual-boot slot
management, partition backup, flash any partition from the web page.

Base: [FlyFish-go/IPQ50XX-Uboot](https://github.com/FlyFish-go/IPQ50XX-Uboot)
(chenxin527 uBootKit lineage), which already supports every ZWRT board
with verified installs. ZWRT builds it per board via GitHub Actions
(`.github/workflows/build-uboot.yml`) and tracks upstream releases.

## Boards

| Board | SoC | Upstream target | Status |
|---|---|---|---|
| Xiaomi/小米 CR8806/CR8808/CR8809 (M79A) | IPQ5018 | ipq50xx (xiaomi_cr8806) | upstream verified (TTL install) |
| Xiaomi/小米 CR8808 (M81) | IPQ5018 | ipq50xx (xiaomi_cr8806) | unverified, same DTS upstream |
| JDCloud/京东云 AX1800 亚瑟 (RE-SS-01) | IPQ6000 | jdcloud_re-ss-01 | upstream supported |
| JDCloud/京东云 AX6600 雅典娜 (RE-CS-02) | IPQ6010 | jdcloud_re-cs-02 | upstream supported |
| Xiaomi/小米 AX3600 | IPQ8071A | xiaomi_ax3600 | upstream supported |

The earlier self-ported build 14 (H3C NX30 base, never flashed) is
superseded by the upstream verified builds; its porting docs stay in
`docs/cr880x/` for reference.

## Reference

- pepe2k/u-boot_mod: web UI design reference (partition list, backup
  download, button-hold mode select, netconsole, writable env).
- 0x5826/uboot-ipq60xx-build: previous JDCloud U-Boot.
- trigsoft CR880X web U-Boot: previous CR880X U-Boot, fallback.
