# H3C U-Boot 首次刷机检查单（备用 M79A，单槽，只写一个 APPSBL 槽位）

> 状态：检查单已备好，**未执行、未授权**。刷不刷由 roy 决定。
> 2026-11-14 备好；依据：`07-build-report.md` §7–§8、`05-build-plan.md` Phase 4–5、
> `build-out-cr880x-14/SHA256SUMS`（已亲自核对哈希与大小）。

## 0. 先说清风险（刷之前必须认）

- 移植版 U-Boot 编好于 2026-11-03，**从没刷过、从没上过电**。
- roy 没有 TTL：刷完如果起不来，看不到任何日志；webterm 只有 U-Boot 自己起来到网页才有。
- 单槽回退**未验证**：如果 SBL 不回退到另一个 APPSBL 槽位，就是砖，只能拆机上编程器/EDL。
- 6.18 内核能不能启动，源码层面已排除 SHA1、加载地址、FIT 配置名、monitor 交接、
  ECC、内核尺寸（27.38 MB，32 MB 窗口内）、pmyy-wt 七月改动——但根因仍未定论，
  只有 RAM 启动实测能定论。
- 只在**备用那台 M79A** 上做，主路由不动。

## 1. 刷前先做：可复现性核对（之前约定的第 1 步，未见已做记录）

- 重编一次 U-Boot，对比哈希与 2026-11-03 的构建是否一致。
- 不一致先停下，查清再谈刷机。

## 2. 备份（SSH 进备用机，全部存到电脑上，刷前核对大小）

- `mtd11`（`0:APPSBL`）、`mtd12`（`0:APPSBL_1`）：各应为 1,310,720 B（0x140000）
- `mtd13`（`0:ART`，校准数据）：应为 1,048,576 B（1 MiB）
- 另存一份 `/proc/mtd` 完整映射
- 记录当前 BOOTCONFIG 的槽位选择值（SBL 默认从哪个 APPSBL 槽启动）
- 工具以设备上实际可用的为准（`nanddump` / `dd`）；没有这些备份，**不准刷**。

## 3. 刷的文件（只认这一个）

- `~/workspace/projects/cr880x-web-uboot-port/build-out-cr880x-14/appsbl.partition.bin`
- 1,310,720 B（0x140000，恰好一个槽位大小），
  sha256 `7049218aea11a7874443e61099266d131accb761bcb2d77161aa18a96fa44771`
- **不要刷 `appsbl.mbn`**（627,864 B，sha256
  `ee54e6f0ba26ed5cf8679d97b7d3563d64e8e117a9421b523c29418b3b1cb104`）——
  那是未填充的镜像本体，`appsbl.partition.bin` 才是 0xFF 填充到槽位大小的待刷文件。

## 4. 刷法（只写一个槽）

- 走 SSH：`mtd write` 到**单一**槽位 `/dev/mtd11` 或 `/dev/mtd12`。
- 槽位选择：若 BOOTCONFIG 能指定非默认槽，写非默认槽；若槽位选择机制未知，
  默认只写 `mtd11`，`mtd12` 保持 trigsoft 不动。
- **不要用 trigsoft 网页刷**：不知道它写一个槽还是两个槽，首次刷机不用它。
- **绝不同时写两个槽。**
- 写完先读回槽位、比对哈希，确认无误**再重启**。

## 5. 重启后验证

- 电脑接 **LAN 口（不是 WAN）**，看 `192.168.10.1` 能不能进 H3C 网页。
- 确认：页面显示 M79A 标签（不是 H3C）、槽位页显示单一合并 `rootfs`、
  备份接口能读回两个 APPSBL 槽。

## 6. 成功后才做的第一件事：RAM 启动测 6.18（不写闪存）

- 在 H3C 救援页上传 Build #6 的 initramfs：
  `~/workspace/projects/build6-diagnosis/extract/openwrt-qualcommax-ipq50xx-xiaomi_cr8806-initramfs-uImage.itb`
  （19,347,884 B，在 32 MiB 上限内；文件名里的型号是文件原名）
- 从 RAM 启动，失败只是卡住，不是砖；在 webterm 里看启动日志，
  看卡在哪一步（FIT 校验 / 解压 / monitor 交接）。

## 7. 如果新 U-Boot 起不来

- **不要**把同一镜像再写进第二个槽（“换个槽试试”不是恢复方案）。
- 按症状判断：完全没反应 → 怀疑 NAND 配置/ECC 或 text-base；
  网页起来但拒绝启动 → 布局模式或 ECC 兼容门控（fail-closed，是安全的失败方式）；
  卡在交接行 → SBL/TZ 的 monitor 探查问题，U-Boot 本身没坏，reset 保持启动仍可进救援页。
- 之后再评估，不要当场补写。
