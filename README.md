# 亿嘉和 YJH-JM10 Armbian

基于 [Armbian Build](https://github.com/armbian/build) 适配亿嘉和 JM10（Rockchip RK3588）主控板，板型为 `yjh-jm10-3588`。

## 版本选择

| 内核分支 / 配置 | 内核版本 | 已编译发行版 | 用途及支持情况 |
| --- | --- | --- | --- |
| `vendor` | 6.1.172 | Debian 13 Trixie | Rockchip BSP 内核，普通 minimal，已验证启动及首次登录 |
| `vendor` + `jm10-bsp` | 6.1.172 | Ubuntu 24.04 Noble | Rockchip 硬件加速用户态，GPU、VPU、RGA、NPU 和 Wi-Fi 扫描实机验证通过 |
| `current` | 6.18.68 | Debian 13 Trixie、Ubuntu 26.04 Resolute | 日常 CPU 计算、服务器，已验证 eMMC HS400 Enhanced Strobe、首次扩容及风扇 |
| `edge` | 7.3.9 | Debian 13 Trixie、Ubuntu 26.04 Resolute | 较新内核、CPU 计算和服务器，已验证 eMMC、首次扩容、风扇、RT5651 声卡和 Wi-Fi 驱动 |
| `legacy` | 5.10 | — | 保留历史配置，待实机验证 |

内核小版本随上游更新，实机验证范围见下文。

普通 `vendor`、`current` 和 `edge` 镜像使用 Armbian 默认 minimal 用户态及板级驱动、固件。`jm10-bsp` 是 `vendor` 的可选硬件加速预设。

## 板级硬件支持

- **eMMC**：`current`、`edge` 使用 8 位 HS400 Enhanced Strobe，首次扩容和读写已通过实机验证。
- **散热及音频**：支持 PWM 风扇温控（首个阈值 55 °C）和 RT5651 声卡。板上卡槽为 SIM 卡槽，设备树已移除 microSD 和耳机口配置。
- **Wi-Fi / 蓝牙**：AP6275PR3 模组（Broadcom BCM43752A2，PCIe ID `14e4:449d`），`vendor` 使用 `pcieh` 驱动，`current`、`edge` 使用上游 `brcmfmac`。`vendor` 已验证无线接口及扫描，`edge` 已验证固件加载和接口注册。`current` 无线实机测试待完成。蓝牙使用 UART1 及 `BCM4362A2.hcd` 固件。
- **主线硬件加速**：`current`、`edge` 保留 GPU、NPU、RGA、JPEG、VPU 的板级设备树及可用内核驱动。`edge` 在安装相应用户态工具后已验证 Mali-G610、Rocket NPU、JPEG、RGA3 core0 以及 H.264、H.265、AV1 硬件解码。RGA3 core1 的主线驱动仍待多核调度支持。普通 minimal 镜像可按需安装用户态库。

无线连接、外接 MV88E6390 DSA 交换机变体及其余外设仍需进一步实机验证。

## Rockchip BSP 硬件加速

使用 `vendor` 6.1 和 `jm10-bsp` 预设，可获得 Rockchip 配套的 GPU、VPU、RGA 和 NPU 用户态驱动、运行库及测试工具。

| 组件 | 预装内容 | 实机验证（Ubuntu 24.04） |
| --- | --- | --- |
| GPU | Mali G610 g29p1，EGL/OpenGL ES、Vulkan、OpenCL | OpenCL 实际计算、EGL/OpenGL ES 渲染器和 Vulkan 设备枚举通过 |
| VPU | Rockchip MPP 1.1.0、FFmpeg Rockchip、MPP 测试工具 | H.264、H.265 硬件编解码及 AV1 硬件解码通过 |
| RGA | librga 1.10.6、RGA2 DMA32 heap、FFmpeg RGA 滤镜 | RGA3 core0、core1 和 RGA2 core0 硬件缩放及像素核对通过 |
| NPU | RKNN Runtime 2.5.0、C/C++ SDK、RKNN Toolkit-Lite2（兼容 Python 版本） | 三个核心的 MobileNet 实际推理通过 |
| Wi-Fi | AP6275P vendor 驱动及固件 | `wlan0` 正常注册，扫描发现 9 个 BSS |

Ubuntu 24.04 Noble BSP 的完整实机测试结果为 **PASS=24、FAIL=0、SKIP=0**。

预设默认使用 Ubuntu 24.04（Python 3.12）。Debian 13 和 Ubuntu 26.04 也可使用该预设编译，RKNN 提供 C/C++ 运行库。Toolkit-Lite2 2.5.0 的官方 Python wheel 支持 Python 3.10–3.12。

## 编译方式

建议使用 Debian 13 的 Linux 环境（至少 8 GB 内存、约 50 GB 可用磁盘）。macOS 可使用 Linux 虚拟机或容器环境。

```bash
git clone https://github.com/faninx/yjh-jm10-armbian.git
cd yjh-jm10-armbian
```

### 普通 minimal 镜像

以下命令编译 Debian 13 Trixie 的 `vendor` 6.1 最小镜像。

```bash
./compile.sh build BOARD=yjh-jm10-3588 BRANCH=vendor \
  RELEASE=trixie BUILD_DESKTOP=no BUILD_MINIMAL=yes KERNEL_CONFIGURE=no \
  COMPRESS_OUTPUTIMAGE=sha,img
```

- `BRANCH=current` 使用 6.18 内核，`BRANCH=edge` 使用 7.3 内核。
- `RELEASE=resolute` 使用 Ubuntu 26.04，也可选择 `RELEASE=noble`（Ubuntu 24.04）。
- MV88E6390 硬改交换机板可在 `vendor` 命令中追加 `JM10_DSA_88E6390=yes`。

### Rockchip BSP 镜像

```bash
./compile.sh build jm10-bsp RELEASE=noble COMPRESS_OUTPUTIMAGE=sha,img
```

`RELEASE=trixie` 或 `RELEASE=resolute` 可切换 BSP 的目标发行版。

### 编译产物

镜像及 SHA256 校验文件位于 `output/images/`，默认输出原始 `.img` 文件。普通 minimal 文件名以 `_minimal.img` 结尾，硬件加速预设在内核版本之后追加 `-bsp`。

## 实机验证

将 [verify-jm10-bsp.py](tools/verify-jm10-bsp.py) 复制到刷有 BSP 镜像的板子上，需要安装 `g++` 时可通过 APT 安装。联网运行会下载并校验官方 RKNN 测试文件。

```bash
sudo python3 verify-jm10-bsp.py --scan-wifi
```

离线验证可将 `mobilenet_v1.rknn` 和 `dog_224x224.jpg` 一并复制到脚本所在目录，再执行 `sudo python3 verify-jm10-bsp.py --offline --scan-wifi`。

`edge` 可将 [verify-jm10.py](tools/verify-jm10.py) 复制到板上执行 `sudo python3 verify-jm10.py`，根据已安装的用户态组件检查硬件功能。

## 配置与源码

- [JM10 板级配置](config/boards/yjh-jm10-3588.csc)
- 内核及设备树补丁：[vendor 6.1](userpatches/kernel/rk35xx-vendor-6.1/)、[current 6.18](userpatches/kernel/archive/rockchip64-6.18/)、[edge 7.3](userpatches/kernel/archive/rockchip64-7.3/)
- BSP：[编译预设](userpatches/config-jm10-bsp.conf)、[集成扩展](extensions/jm10-vendor-bsp.sh)、[验证脚本](tools/verify-jm10-bsp.py)
- BSP 用户态组件：[Mali](https://github.com/ginkage/libmali-rockchip)、[Rockchip MPP](https://github.com/rockchip-linux/mpp)、[librga](https://github.com/airockchip/librga)、[RKNN Toolkit2](https://github.com/airockchip/rknn-toolkit2)、[FFmpeg Rockchip](https://github.com/nyanmisaka/ffmpeg-rockchip)

## 上游与许可证

- [Armbian Build](https://github.com/armbian/build)、[Armbian 开发文档](https://docs.armbian.com/Developer-Guide_Overview/)
- [贡献指南](CONTRIBUTING.md)、[贡献者](CREDITS.md)
- [GPL-2.0 许可证](LICENSE)
