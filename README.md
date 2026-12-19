# ZWRT U-Boot

Minimal web U-Boot for ZWRT-supported routers. Four actions only:
flash any partition, backup, clear config, reboot. Fewest features,
key functions only; a mistake must not brick the device.

Base: [FlyFish-go/IPQ50XX-Uboot](https://github.com/FlyFish-go/IPQ50XX-Uboot)
pinned at `6f1f3df8`, built per board via GitHub Actions. Our changes
live in `web/` (minimal page) and `src/` (overlay files), applied at
build time. Board parameters live in `boards/<board>/board.json`;
adding hardware means adding a directory, not editing build logic.

## Boards

| Board | SoC | Upstream target | Status |
|---|---|---|---|
| Xiaomi/小米 CR8806/CR8808/CR8809 (M79A) | IPQ5018 | ipq50xx | upstream verified, not device-verified here |
| Xiaomi/小米 CR8808 (M81) | IPQ5018 | ipq50xx | unverified |
| Xiaomi/小米 CR8816/CR8818/CR8819 (B) | IPQ5018 | — | no upstream support |
| JDCloud/京东云 AX1800 亚瑟 (RE-SS-01) | IPQ6000 | jdcloud_re-ss-01 | build verified, not device-verified |
| JDCloud/京东云 AX6600 雅典娜 (RE-CS-02) | IPQ6010 | jdcloud_re-cs-02 | build verified, not device-verified |
| Xiaomi/小米 AX3600 | IPQ8071A | xiaomi_ax3600 | build verified, not device-verified |

No image here is device-verified yet. Do not flash without a backup
of APPSBL/APPSBL_1/ART and a recovery path.

## Design

- `docs/design.md` — interface and safety rules
- `docs/restructure.md` — project structure
- `src/OVERLAY.md` — every file replaced in the upstream tree
