# ZWRT U-Boot

Web U-Boot for ZWRT-supported routers. One project, one build target per board.

## Boards

| Board | SoC | Status |
|---|---|---|
| CR880X (M79A/M81) | IPQ5018 | build 14, not flash-verified |
| JDCloud RE-SS-01/RE-CS-02 | IPQ6018 | planned |
| Xiaomi AX3600 | IPQ8071 | planned |

Adding a board: add `boards/<board>/` with its DTS and defconfig.
