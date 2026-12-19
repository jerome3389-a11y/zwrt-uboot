# ZWRT U-Boot

[English](#english) · [中文](#中文)

## English

Minimal web U-Boot for ZWRT-supported routers. One page, four
actions: flash any partition, backup, clear config, reboot. Fewest
features, key functions only; a mistake must not brick the device.
Once it works it almost never updates: stability first, and adding
a new device stays easy.

Base: [FlyFish-go/IPQ50XX-Uboot](https://github.com/FlyFish-go/IPQ50XX-Uboot)
pinned at `6f1f3df8`, built per board via GitHub Actions. Our changes
live in `web/` (minimal page) and `src/` (overlay files), applied at
build time. Board parameters live in `boards/<board>/board.json`;
adding hardware means adding a directory, not editing build logic.

Release images are named by board: a generic image carries the
generic name, a single-board image carries the hardware name.

| Image | Board | SoC | Status |
|---|---|---|---|
| ZWRT-UBoot-CR880X.bin | Xiaomi CR8806/CR8808/CR8809 (M79A/M81) | IPQ5018 | build verified, not device-verified |
| ZWRT-UBoot-RE-SS-01.bin | JDCloud AX1800 (RE-SS-01) | IPQ6000 | build verified, not device-verified |
| ZWRT-UBoot-RE-CS-02.bin | JDCloud AX6600 (RE-CS-02) | IPQ6010 | build verified, not device-verified |
| ZWRT-UBoot-AX3600.bin | Xiaomi AX3600 | IPQ8071A | build verified, not device-verified |

Xiaomi CR8816/CR8818/CR8819 (B version) has no upstream support and
no image.

Verification so far: four targets build in Actions, the embedded
web page passes the fsdata gate (gzip stream valid on any Perl
version), and the images were reverse-compared against the working
trigsoft CR880X web U-Boot and chenxin527's released uBootKit
images — same U-Boot 2016.01, same ELF entry, same image size,
same failsafe write targets. No image is device-verified yet. Do
not flash without a backup of APPSBL/APPSBL_1/ART and a recovery
path.

## 中文

ZWRT 支持路由器的极简 web U-Boot。一页四动作：刷任意分区、
备份、清配置、重启。功能最少，只留关键功能；误操作不能变砖。
成功之后几乎不更新：稳定优先，加新设备容易。

底包：[FlyFish-go/IPQ50XX-Uboot](https://github.com/FlyFish-go/IPQ50XX-Uboot)
钉在 `6f1f3df8`，GitHub Actions 按板编译。我们的改动在 `web/`
（极简页）和 `src/`（覆盖文件），构建时应用。板参数在
`boards/<board>/board.json`；加硬件是加目录，不改构建逻辑。

Release 镜像按板命名：通用镜像写通用名，单板镜像写硬件名。

| 镜像 | 板 | SoC | 状态 |
|---|---|---|---|
| ZWRT-UBoot-CR880X.bin | 小米 CR8806/CR8808/CR8809 (M79A/M81) | IPQ5018 | 编译验证，未实机验证 |
| ZWRT-UBoot-RE-SS-01.bin | 京东云 AX1800 亚瑟 (RE-SS-01) | IPQ6000 | 编译验证，未实机验证 |
| ZWRT-UBoot-RE-CS-02.bin | 京东云 AX6600 雅典娜 (RE-CS-02) | IPQ6010 | 编译验证，未实机验证 |
| ZWRT-UBoot-AX3600.bin | 小米 AX3600 | IPQ8071A | 编译验证，未实机验证 |

小米 CR8816/CR8818/CR8819（B 版）上游不支持，无镜像。

已验证：四目标 Actions 编译成功，内嵌 web 页过 fsdata 门
（gzip 流在任何 Perl 版本下有效），镜像与可用的 trigsoft
CR880X web U-Boot、chenxin527 已发布的 uBootKit 镜像逆向
交叉对比一致——同为 U-Boot 2016.01、ELF 入口相同、镜像
大小相同、failsafe 写入目标相同。尚无镜像实机验证。没有
APPSBL/APPSBL_1/ART 备份和恢复路径，不要刷。

## Design / 设计

- `docs/design.md` — interface and safety rules
- `docs/restructure.md` — project structure
- `src/OVERLAY.md` — every file replaced in the upstream tree
