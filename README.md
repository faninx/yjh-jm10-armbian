<h2 align="center">
  <a href=#><img src="https://raw.githubusercontent.com/armbian/.github/master/profile/logosmall.png" alt="Armbian logo"></a>
  <br><br>
</h2>

# Armbian Linux Build Framework

## 亿嘉和 YJH-JM10（RK3588）

本仓库包含亿嘉和 JM10 主控板的 Armbian 适配。编译时使用 `BOARD=yjh-jm10-3588`。

### 支持情况

| `BRANCH` | 已验证的内核 | 实机验证范围 |
| --- | --- | --- |
| `vendor` | 6.1.172 | 普通版 Trixie 最小镜像可启动，并能进入首次登录流程。 |
| `current` | 6.18.68 | 已验证 eMMC HS400 Enhanced Strobe、首次扩容和风扇转动。 |
| `edge` | 7.3.9 | 已验证 eMMC HS400 Enhanced Strobe、首次扩容、温区和风扇设备注册。RT5651 声卡可识别，启动日志中未出现 IRQ 0 报错。WiFi 已验证：BCM43752 PCIe 枚举、brcmfmac 驱动绑定和固件加载正常。 |

`current` 和 `edge` 默认使用 8 位 eMMC、HS400 Enhanced Strobe，时钟上限为 200 MHz。两者沿用 U-Boot 设置的 eMMC 引脚，并保留 RT5651 扬声器路由。风扇的首个温控阈值为 55 °C。板上的卡槽是 SIM 卡槽，设备树已移除 microSD 和耳机口配置。

`current` 和 `edge` 定位为 CPU 计算及服务器用途，保留已有的 GPU、NPU、RGA、JPEG 和 VPU 设备树适配及内核驱动。`edge` 已在 JM10 上验证 Mali-G610、Rocket NPU 推理、JPEG 解码、RGA3 core0 缩放，以及 Ubuntu 26.04 下的 H.264、H.265 和 AV1 硬件解码。

镜像取消板级额外安装的 Mesa、OpenCL、Teflon、LiteRT、FFmpeg、GStreamer 和加速验证工具，同时保留 Wi-Fi 和蓝牙所需软件。需要加速功能时可自行安装相应用户态库。使用 Rockchip BSP 驱动及配套用户态库的场景可选择 `vendor` 6.1。

[`tools/verify-jm10.py`](tools/verify-jm10.py) 保留 `edge` 的硬件验证功能。依赖额外用户态工具的测试会在缺少工具时显示 `SKIP`。

```bash
sudo python3 tools/verify-jm10.py
```

以上版本是实机测试记录，构建时的小版本会随内核分支更新。`legacy`、外接 DSA 交换机变体及其他外设功能待进一步实机验证。

### 无线网卡

板载模组丝印为 `AP6275PR3 C115202F`，芯片是 Broadcom BCM43752A2。JM10 的无线模组使用 PCIe 接口。Rockchip vendor 6.1 的 `dhd_config.c` 把 `ap6275p` 映射到 PCIe 固件 `bcm43752a2_pcie_ag`。实机枚举的 PCI ID 为 `14e4:449d`。

`current` 和 `edge` 改用上游 `brcmfmac` 驱动，PCI ID 为 `14e4:449d`，固件 `brcmfmac43752-pcie.bin`、`.clm_blob` 和 `.txt` 由 `armbian-firmware` 提供。设备树沿用 vendor 接线：PCIe 复位为 GPIO1 PB4，模组电源使能为 GPIO0 PB2（`vcc3v3_pcie30` 稳压器），host wake 为 GPIO3 PB1。WiFi 节点参考上游 `rk3588-blueberry-edge-v12-linux.dts` 的写法。

蓝牙经 uart1 由 `brcm_patchram_plus` 处理，固件为 `BCM4362A2.hcd`。

`edge` 实机已枚举 BCM43752 rev 02，`brcmfmac` 绑定成功并加载 `brcmfmac43752-pcie` 固件。系统将 `wlan0` 改名为 `wlP2p33s0`。日志中的 `no txcap_blob available` 表示缺少可选固件文件，驱动会继续初始化。Wi-Fi 扫描、实际连接及 `current` 的实机测试待验证。

板上确认无线：

```bash
lspci -nnk -d 14e4:449d
dmesg | grep -i brcmfmac
readlink -f /sys/bus/pci/devices/0002:21:00.0/of_node
iw dev
```

最小镜像使用 netplan 和 systemd-networkd。连接 Wi-Fi 时在 `/etc/netplan` 增加一份无线配置，根据 `iw dev` 确认实际接口名。

```yaml
network:
  version: 2
  renderer: networkd
  wifis:
    wl-p2p33s0:
      match:
        name: "wl*"
      dhcp4: true
      access-points:
        "your-ssid":
          password: "your-password"
```

### 编译 Debian Trixie 最小镜像

建议在 Debian 13 的 Linux 环境中构建。macOS 用户可使用 Linux 虚拟机。主机空间和内存要求见下方 [Build Host Requirements](#build-host-requirements)。

```bash
git clone https://github.com/faninx/yjh-jm10-armbian.git
cd yjh-jm10-armbian

./compile.sh build BOARD=yjh-jm10-3588 BRANCH=current \
  RELEASE=trixie BUILD_DESKTOP=no BUILD_MINIMAL=yes KERNEL_CONFIGURE=no
```

将 `BRANCH=current` 改为 `BRANCH=edge` 可编译 7.3 内核镜像，改为 `BRANCH=vendor` 可编译 Rockchip 6.1 内核镜像。有 MV88E6390 硬改交换机的板子可在 `vendor` 命令中追加 `JM10_DSA_88E6390=yes`，选择对应的 DSA 设备树。

镜像和 SHA-256 校验文件位于 `output/images/`。默认文件名包含 Armbian 版本、板型、发行版和内核版本，例如 `Armbian-unofficial_27.02.0-trunk_Yjh-jm10-3588_trixie_current_6.18.68_minimal.img`。

板级配置见 [JM10 板卡配置](config/boards/yjh-jm10-3588.csc)。设备树和内核补丁分别位于 [`vendor` 6.1](userpatches/kernel/rk35xx-vendor-6.1/)、[`current` 6.18](userpatches/kernel/archive/rockchip64-6.18/) 和 [`edge` 7.3](userpatches/kernel/archive/rockchip64-7.3/)。

### Rockchip BSP 硬件加速镜像

`vendor` 6.1 已包含 Mali Valhall、Rockchip MPP、RGA 和 RKNPU 内核驱动。启用 `jm10-bsp` 预设可集成对应用户态库和工具。

| 组件 | 集成内容 |
| --- | --- |
| GPU | Mali G610 g29p1，EGL/OpenGL ES、Vulkan、OpenCL |
| VPU | Rockchip MPP 1.1.0（API 1.3.10），`mpi_dec_test`、`mpi_enc_test`、RKMPP FFmpeg |
| 2D 加速 | librga 1.10.6、`rgaImDemo`，FFmpeg RGA 滤镜 |
| NPU | RKNN Runtime 2.5.0、C/C++ API 头文件、兼容 Python 版本的 Toolkit-Lite2 |

预设默认使用 Ubuntu 24.04 Noble（Python 3.12），以支持 RKNN Toolkit-Lite2。Debian Trixie 和 Ubuntu 26.04 也可编译 BSP 镜像，其中 RKNN 提供 C/C++ 运行库。官方 Toolkit-Lite2 2.5.0 的 wheel 支持 Python 3.10、3.11 和 3.12，预设会按实际 Python 版本安装。

```bash
./compile.sh build jm10-bsp
./compile.sh build jm10-bsp RELEASE=trixie
```

对应配置文件为 [`userpatches/config-jm10-bsp.conf`](userpatches/config-jm10-bsp.conf)，集成逻辑见 [`extensions/jm10-vendor-bsp.sh`](extensions/jm10-vendor-bsp.sh)。BSP 镜像文件名包含 `-bsp` 后缀，便于识别。

刷机后可使用以下命令检查用户态驱动和硬件设备。

```bash
ls /dev/mali0 /dev/mpp_service /dev/rga
sudo cat /sys/kernel/debug/rknpu/version
eglinfo -B
vulkaninfo --summary
clinfo -l
ffmpeg -hide_banner -decoders | grep rkmpp
ffmpeg -hide_banner -encoders | grep rkmpp
ffmpeg -hide_banner -filters | grep rkrga
/opt/jm10-rknn/bin/python -c 'from rknnlite.api import RKNNLite'
```

RKNN Python 环境位于 `/opt/jm10-rknn`，仅在支持的 Python 版本下提供。RKNN 推理需要转换好的 RK3588 `.rknn` 模型。

使用 [`tools/verify-jm10-bsp.py`](tools/verify-jm10-bsp.py) 在实机验证 GPU OpenCL 计算、RKMPP H.264/HEVC/AV1 解码、H.264/HEVC 编码、RGA 各核心缩放以及 RKNN MobileNet 三核心推理。脚本核对像素、向量计算结果和 NPU 分类结果，还会检查 AP6275P 的 PCIe 设备、驱动、固件和无线接口。

将脚本复制到板上运行。首次运行会下载固定版本的官方 RK3588 MobileNet 示例模型和图片。也可将 `output/jm10-vendor-test-data/` 中的模型和图片复制到脚本所在目录，实现离线测试。

```bash
sudo python3 verify-jm10-bsp.py
sudo python3 verify-jm10-bsp.py --offline --scan-wifi
```

`--scan-wifi` 可选，要求无线接口已启用。脚本使用官方示例的 Shih-Tzu 分类（索引 156）作为 NPU 正确性参考。完整测试仍需在 JM10 实机运行。

用户态组件来源：[Mali](https://github.com/ginkage/libmali-rockchip)、[Rockchip MPP](https://github.com/rockchip-linux/mpp)、[librga](https://github.com/airockchip/librga)、[RKNN Toolkit2](https://github.com/airockchip/rknn-toolkit2)、[FFmpeg Rockchip](https://github.com/nyanmisaka/ffmpeg-rockchip)。

## Purpose of This Repository

The **Armbian Linux build framework** builds customizable OS images based on **Debian** or **Ubuntu** for **single-board computers (SBCs)** and other embedded devices. It assembles the kernel, bootloader, firmware, device trees and root filesystem into a reproducible image, with per-board and per-family configuration.

> **Looking for prebuilt images?** Use [Armbian Imager](https://github.com/armbian/imager/releases) — the easiest way to download and flash Armbian to an SD card or USB drive. Available for Linux, macOS and Windows.

## Quick Start

```bash
git clone https://github.com/armbian/build
cd build
./compile.sh
```

<a href="#armbian-linux-build-framework"><img src=".github/README.gif" alt="Build demonstration" width="100%"></a>

The entrypoint `compile.sh` sources `lib/single.sh` and dispatches into the framework in `lib/`. Build-time options can be passed on the command line, for example:

```bash
./compile.sh BOARD=orangepi5 BRANCH=current RELEASE=trixie BUILD_MINIMAL=yes KERNEL_CONFIGURE=no
```

## Build Host Requirements

### Hardware

- **RAM:** ≥ 8 GB (less with `KERNEL_BTF=no`)
- **Disk:** ~50 GB free space
- **Architecture:** x86_64, aarch64 or riscv64

### Operating System

- **Native builds:** Armbian / Debian 13 (Trixie)
- **Containerized:** any Docker-capable Linux
- **Windows:** WSL2 with Armbian / Debian 13 (Trixie)

### Software

- Superuser privileges (`sudo` or root)
- An up-to-date host (outdated Docker or other tooling can cause failures)

## Repository Layout

| Path | Contents |
|:--|:--|
| `compile.sh` | Build entrypoint; sources `lib/single.sh` and invokes the CLI |
| `lib/` | Core build framework |
| `config/` | Board, CLI and distribution configuration |
| `config/boards/` | One file per board; the extension marks its support status (see below) |
| `config/cli/` | CLI package selections per release |
| `config/distributions/` | Debian/Ubuntu distribution status and base definitions |
| `config/its/` | Image Tree Source files for FIT image builds |
| `patch/` | Kernel, U-Boot and ATF patch sets organized by family/version |
| `packages/` | In-tree package sources, blobs and BSP material |
| `extensions/` | Optional build extensions enabled via `ENABLE_EXTENSIONS=` |
| `tools/` | Developer helpers (`mk_format_patch`, `unifying_configs`) |
| `action.yml` | GitHub composite action definition ("Rebuild Armbian") |

### Board config extensions

Files under `config/boards/` use an extension that signals support status:

| Extension | Meaning |
|:--|:--|
| `.conf` | Standard board configuration |
| `.csc` | Community maintained / unstable (no active Armbian maintainer) |
| `.wip` | Work in progress |
| `.eos` | End of life |
| `.tvb` | TV box, community supported (no Armbian maintainer) |

See [`config/boards/README.md`](config/boards/README.md) for the full list of per-board variables (e.g. `BOARD_NAME`, `BOARD_VENDOR`, `BOARDFAMILY`, `BOOTCONFIG`, `KERNEL_TARGET`, `SERIALCON`, `MODULES`, `DEFAULT_OVERLAYS`).

## Built With

- **Bash** — build framework in `lib/`, entrypoint `compile.sh`, board/family config files and most of `extensions/`
- **Python** — developer and build helpers invoked by the framework (e.g. `mkbootarea.py` under `packages/blobs/`)
- **Make / Kbuild** — kernel and U-Boot build systems invoked by the framework; overlay `Makefile`s under `patch/kernel/archive/*/overlay/`; in-tree C helpers such as `packages/bsp/boardcon-em3588/rtk_hciattach/`
- **Device Tree Source** (`.dts` / `.dtsi` / `.dtso`) — board and overlay sources carried under `patch/`
- **GitHub Actions** (YAML) — repository automation under `.github/workflows/`
- **Patch series** — thousands of `*.patch` files under `patch/` applied to kernel, U-Boot and ATF trees

## Continuous Integration

Repository automation (board/maintainer data sync, labeling, security scanning, artifact builds, mirroring, etc.) lives in `.github/workflows/`. For a live overview of workflow runs and status, see:

👉 **[CI overview for `armbian/build`](https://actions.armbian.com/?repo=build)**

Self-hosted runner setup notes live in [`.github/workflows/README.md`](.github/workflows/README.md).

## Using the GitHub Action

This repository publishes a composite action (`action.yml`, "Rebuild Armbian") that can be consumed from other workflows to build an image or a kernel.

| Input | Required | Default |
|:--|:--|:--|
| `armbian_token` | yes | — |
| `armbian_target` | no | `kernel` |
| `armbian_board` | no | `uefi-x86` |
| `armbian_branch` | no | `main` |
| `armbian_kernel_branch` | no | `current` |
| `armbian_release` | no | `noble` |
| `armbian_ui` | no | `minimal` |
| `armbian_compress` | no | `sha,img,xz` |
| `armbian_extensions` | no | *(empty)* |
| `armbian_artifacts` | no | `build/output/images/` |

See `action.yml` for the full input list (versioning, signing, publishing and release-metadata options).

## Contributing

Contributions are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how to report issues, how to prepare patches (including the `./compile.sh CREATE_PATCHES="yes"` flow) and the PR / labeling conventions. The `.github/labels.yml` file is the source of truth for labels.

## Resources

- **[Documentation](https://docs.armbian.com/Developer-Guide_Overview/)** — building, configuring and customizing
- **[Website](https://www.armbian.com)** — news, features and supported boards
- **[Blog](https://blog.armbian.com)** — development updates and technical articles
- **[Forums](https://forum.armbian.com)** — community support and discussion

## Support

### Community Forums

👉 [forum.armbian.com](https://forum.armbian.com)

### Real-time chat

👉 [Community chat (IRC / Discord)](https://docs.armbian.com/Community_IRC/)

### Paid consultation

For commercial projects, guaranteed response times, or advanced needs, paid support is available from Armbian maintainers.
👉 [Contact us](https://www.armbian.com/contact)

## Contributors

Thank you to everyone who has contributed to Armbian.

<a href="https://github.com/armbian/build/graphs/contributors">
  <img alt="Contributors" src="https://contrib.rocks/image?repo=armbian/build" />
</a>

See also [`CREDITS.md`](CREDITS.md).

## Armbian Partners

Our [partnership program](https://forum.armbian.com/subscriptions) supports Armbian's development and community. Learn more about [our Partners](https://armbian.com/partners).

## License

Released under the **GNU General Public License v2.0**. See [`LICENSE`](LICENSE) for the full text.
