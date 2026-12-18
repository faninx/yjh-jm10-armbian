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

`current` 和 `edge` 默认集成 Mesa GPU 驱动。`edge` 已在 JM10 上验证 Mali-G610、JPEG 硬件解码和 RGA3 core0 硬件缩放。三个 Rocket NPU 核心均已完成驱动注册，实际推理待实机验证。当前 RGA3 主线驱动只启用第一个核心。

Trixie 和 Ubuntu 26.04 的 `edge` 镜像还集成 Mesa OpenCL、Teflon、LiteRT、GStreamer、V4L2 工具和 BlueZ。LiteRT 位于 `/opt/jm10-npu`。Trixie 使用 Mesa Backports，GStreamer 仍使用发行版的 1.26 系列。Ubuntu 提供 GStreamer 1.28，支持 RK3588 HEVC 解码器所需的新 V4L2 控制。新版用户态组件可使用 [`tools/verify-jm10.py`](tools/verify-jm10.py) 在板上验证。

以上版本是实机测试记录，构建时的小版本会随内核分支更新。`legacy`、外接 DSA 交换机变体及其他外设功能待进一步实机验证。

### 无线网卡

板载模组丝印为 `AP6275PR3 C115202F`，芯片是 Broadcom BCM43752A2。该模组走 PCIe，不是 SDIO：Rockchip vendor 6.1 的 `dhd_config.c` 把 `ap6275p` 映射到 PCIe 固件 `bcm43752a2_pcie_ag`，所有使用该模组的 BSP 设备树都没有 `&sdio` 节点，vendor 6.1 的启动日志里也看不到 SDIO 控制器。

`current` 和 `edge` 改用上游 `brcmfmac` 驱动，PCI ID 为 `14e4:449d`，固件 `brcmfmac43752-pcie.bin`、`.clm_blob` 和 `.txt` 由 `armbian-firmware` 提供。设备树沿用 vendor 接线：PCIe 复位为 GPIO1 PB4，模组电源使能为 GPIO0 PB2（`vcc3v3_pcie30` 稳压器），host wake 为 GPIO3 PB1。WiFi 节点参考上游 `rk3588-blueberry-edge-v12-linux.dts` 的写法。

蓝牙经 uart1 由 `brcm_patchram_plus` 处理，固件为 `BCM4362A2.hcd`。

实机验证结果：`lspci` 显示 `14e4:449d` BCM43752 rev 02，`brcmfmac` 绑定成功并加载 `brcmfmac43752-pcie` 固件。接口由 `wlan0` 改名为 `wlP2p33s0`，这是 brcmfmac 的默认命名。日志里的 `no txcap_blob available` 只表示缺少可选 blob，不影响工作。

板上确认无线：

```bash
lspci -nn | grep -i broadcom
dmesg | grep -i brcmfmac
iw dev
```

镜像使用 netplan 和 systemd-networkd，没有 NetworkManager。连接 WiFi 时在 `/etc/netplan` 增加一份无线配置，注意接口名是 `wl*` 而不是 `wlan*`：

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
