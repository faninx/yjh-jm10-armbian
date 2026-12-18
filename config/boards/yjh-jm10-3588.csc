# Yijiahe JM10-3588 Rockchip RK3588 Octa core 4GB-32GB eMMC GBE HDMI PCIe SATA USB3 WiFi 4G 5G
BOARD_NAME="Yijiahe JM10-3588"
BOARDFAMILY="rockchip-rk3588"
BOOT_SOC="rk3588"
BOARD_MAINTAINER="r-mt"
KERNEL_TARGET="legacy,vendor,current,edge"
BOOTCONFIG="rk3588_defconfig"

#JM10_DSA_88E6390="yes"
#如果不想用交换机 把JM10_DSA_88E6390="yes"前面加#注释掉
#硬改dsa交换机 设置 JM10_DSA_88E6390="yes" 内核版本这里使用vendor 6.1x, legacy 5.10内核未测试
#./compile.sh build BOARD=yjh-jm10-3588 BRANCH=legacy BUILD_DESKTOP=no BUILD_MINIMAL=yes  KERNEL_CONFIGURE=no RELEASE=jammy DOWNLOAD_MIRROR=china MAINLINE_MIRROR=tuna GITHUB_MIRROR=ghproxy
#./compile.sh build BOARD=yjh-jm10-3588 BRANCH=vendor BUILD_DESKTOP=no BUILD_MINIMAL=yes  KERNEL_CONFIGURE=no RELEASE=noble DOWNLOAD_MIRROR=china MAINLINE_MIRROR=tuna GITHUB_MIRROR=ghproxy


# 根据 DSA 开关动态选择设备树文件
if [[ ${JM10_DSA_88E6390} = "yes" ]] && [[ ${BRANCH} = "vendor" || ${BRANCH} = "legacy" ]]; then
	BOOT_FDT_FILE="rockchip/rk3588-yjh-jm10-dsa.dtb"
else
	BOOT_FDT_FILE="rockchip/rk3588-yjh-jm10.dtb"
fi
BOOT_LOGO="desktop"
FULL_DESKTOP="no"

IMAGE_PARTITION_TABLE="gpt"
# ENABLE_EXTENSIONS="mesa-vpu"
# SRC_EXTLINUX="yes"
# SRC_CMDLINE="rootwait earlycon=uart8250,mmio32,0xfeb50000 console=ttyFIQ0 irqchip.gicv3_pseudo_nmi=0 rootfstype=ext4"

function extension_prepare_config__JM10_gpu_userspace() {
	[[ ${BRANCH} == "current" || ${BRANCH} == "edge" ]] || return 0
	local -a mesa_packages=(libegl-mesa0 libgl1-mesa-dri libglx-mesa0 libgbm1 mesa-vulkan-drivers)
	add_packages_to_image libegl1 libgl1 libgles2 libvulkan1 mesa-utils vulkan-tools

	if [[ ${BRANCH} == "edge" && ( ${RELEASE} == "trixie" || ${RELEASE} == "resolute" ) ]]; then
		mesa_packages+=(mesa-opencl-icd mesa-teflon-delegate)
		add_packages_to_image clinfo v4l-utils strace bluez python3-venv ffmpeg \
			gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad
	fi

	if [[ ${BRANCH} == "edge" && ${RELEASE} == "trixie" ]]; then
		local package
		for package in "${mesa_packages[@]}"; do
			add_packages_to_image "${package}/trixie-backports"
		done
	else
		add_packages_to_image "${mesa_packages[@]}"
	fi
}

function post_family_tweaks__JM10_accelerator_userspace() {
	[[ ${BRANCH} == "edge" && ( ${RELEASE} == "trixie" || ${RELEASE} == "resolute" ) ]] || return 0
	if [[ ${RELEASE} == "trixie" ]]; then
		install -d -m 755 "${SDCARD}/etc/apt/preferences.d" "${SDCARD}/etc/profile.d"
		cat > "${SDCARD}/etc/apt/preferences.d/jm10-mesa-backports" <<-'EOF_PIN'
			Package: src:mesa
			Pin: release n=trixie-backports
			Pin-Priority: 990
		EOF_PIN
		printf '%s\n' 'export RUSTICL_ENABLE="${RUSTICL_ENABLE:-panfrost}"' > "${SDCARD}/etc/profile.d/jm10-opencl.sh"
	fi

	display_alert "${BOARD}" "Installing LiteRT in /opt/jm10-npu" "info"
	chroot_sdcard python3 -m venv /opt/jm10-npu
	do_with_retries 3 chroot_sdcard /opt/jm10-npu/bin/python -m pip install \
		--disable-pip-version-check --no-cache-dir --only-binary=:all: ai-edge-litert==2.5.0
	chroot_sdcard "/opt/jm10-npu/bin/python -c 'import numpy; from ai_edge_litert.interpreter import Interpreter, OpResolverType, load_delegate'"
	test -f "${SDCARD}/usr/lib/teflon/libteflon.so"
}


function extension_prepare_config__JM10_wifi_userspace() {
	[[ ${BRANCH} == "current" || ${BRANCH} == "edge" ]] || return 0
	add_packages_to_image iw wpasupplicant pciutils
	return 0
}


function post_family_tweaks__JM10-3588_wifi() {
	[[ ${BRANCH} == "current" || ${BRANCH} == "edge" ]] || return 0

	# The AP6275P module is a PCIe device, brcmfmac binds it through the PCI id
	install -d -m 755 "${SDCARD}/etc/modules-load.d"
	printf '%s\n' 'brcmfmac' > "${SDCARD}/etc/modules-load.d/jm10-wifi.conf"
	return 0
}


function post_family_tweaks_bsp__JM10-3588() {
	display_alert "$BOARD" "Installing rk3588-bluetooth.service" "info"

	# Bluetooth on this board is handled by a Broadcom (AP6275PR3) chip and requires
	# a custom brcm_patchram_plus binary, plus a systemd service to run it at boot time
	install -m 755 $SRC/packages/bsp/rk3399/brcm_patchram_plus_rk3399 $destination/usr/bin
	cp $SRC/packages/bsp/rk3399/rk3399-bluetooth.service $destination/lib/systemd/system/rk3588-bluetooth.service

	# Reuse the service file, ttyS0 -> ttyS6; BCM4345C5.hcd -> BCM4362A2.hcd
	sed -i 's/ttyS0/ttyS1/g' $destination/lib/systemd/system/rk3588-bluetooth.service
	sed -i 's/BCM4345C5.hcd/BCM4362A2.hcd/g' $destination/lib/systemd/system/rk3588-bluetooth.service
	return 0
}

function post_family_tweaks__JM10-3588_naming_audios() {
	display_alert "$BOARD" "Renaming JM10-3588 audios" "info"
	mkdir -p $SDCARD/etc/udev/rules.d/
	echo 'SUBSYSTEM=="sound", ENV{ID_PATH}=="platform-hdmi0-sound", ENV{SOUND_DESCRIPTION}="HDMI0 Audio"' > $SDCARD/etc/udev/rules.d/90-naming-audios.rules
	return 0
}

function extension_prepare_config__dsa() {
	if [[ ${JM10_DSA_88E6390} = "yes" ]] && [[ ${BRANCH} = "vendor" || ${BRANCH} = "legacy" ]] && [[ ${BUILD_DESKTOP} = "no" ]]; then
		display_alert "jm10-3588" "Only for Jm10 Hard Change Enabling MV88E6XXX Img Name -dsa" "info"
		EXTRA_IMAGE_SUFFIXES+=("-dsa")
	fi
}

function custom_kernel_config__JM10-3588_MV88E6XXX() {
	[[ ${BRANCH} = "vendor" || ${BRANCH} = "legacy" ]] || return 0
	#if [[ ${JM10_DSA_88E6390} = "yes" ]] && [[ ${BRANCH} = "vendor" || ${BRANCH} = "legacy" ]]; then
		display_alert "jm10-3588" "Only for Jm10 Hard Change Enabling MV88E6XXX HASH" "info"
		kernel_config_modifying_hashes+=(
			"CONFIG_NET_VENDOR_MARVELL=y"
			"CONFIG_NET_DSA=m"
			"CONFIG_NET_DSA_MV88E6XXX=m"
			"CONFIG_NET_DSA_MV88E6XXX_PTP=y"
			"CONFIG_MVMDIO=y"
		)

		if [[ -f .config ]] && [[ "${KERNEL_CONFIGURE:-yes}" != "yes" ]]; then
			display_alert "jm10-3588" "Only for Jm10 Hard Change Enabling dsa MV88E6XXX" "info"
			kernel_config_set_y CONFIG_NET_VENDOR_MARVELL
			kernel_config_set_m CONFIG_NET_DSA
			kernel_config_set_m CONFIG_NET_DSA_MV88E6XXX
			kernel_config_set_y CONFIG_NET_DSA_MV88E6XXX_PTP
			kernel_config_set_y CONFIG_MVMDIO
			run_kernel_make olddefconfig
		fi
	#fi
}


function post_family_tweaks__JM10-3588_enable_services() {
	display_alert "fix armbian upgrade; hold kernel and dtb"
	chroot_sdcard apt-mark hold "linux-image-${BRANCH}-${LINUXFAMILY}" "linux-dtb-${BRANCH}-${LINUXFAMILY}" "linux-u-boot-${BOARD}-${BRANCH}"

	display_alert "$BOARD" "Enabling rk3588-bluetooth.service" "info"
	chroot_sdcard_apt_get_install rfkill
	chroot_sdcard systemctl enable rk3588-bluetooth.service

	if [[ ${JM10_DSA_88E6390} = "yes" ]] && [[ ${BRANCH} = "vendor" || ${BRANCH} = "legacy" ]] && [[ ${BUILD_DESKTOP} = "no" ]]; then
		#Only for Jm10 Hard Change. del /etc/netplan/10-dhcp-all-interfaces.yaml and add 10-dsa-MV88E6XXX-br0.yaml
		#桌面配置	网络使用NetworkManager,自行图形化配置网桥,暂不用10-dsa-MV88E6XXX-br0.yaml配置网桥
		display_alert "$BOARD" "Only for Jm10 Hard Change del 10-dhcp-all-interfaces.yaml and add 10-dsa-MV88E6XXX-br0.yaml" "info"
		rm -rf ${SDCARD}/etc/netplan/*.yaml
		cat <<- EOF > "${SDCARD}/etc/netplan/10-dsa-MV88E6XXX-br0.yaml"
# Let NetworkManager manage all devices on this system
network:
  version: 2
  renderer: networkd
  ethernets:
    eth1:
      dhcp4: no
      dhcp6: no
    eth2:
      dhcp4: no
      dhcp6: no
    eth3:
      dhcp4: no
      dhcp6: no
    eth4:
      dhcp4: no
      dhcp6: no
    eth5:
      dhcp4: no
      dhcp6: no
    eth6:
      dhcp4: no
      dhcp6: no
    eth7:
      dhcp4: no
      dhcp6: no 
    eth8:
      dhcp4: no
      dhcp6: no
  bridges:
    br0:
      interfaces:
        - eth1
        - eth2
        - eth3
        - eth4
        - eth5
        - eth6
        - eth7
        - eth8
      dhcp4: yes
      dhcp6: yes
      #addresses:
      #  - 192.168.3.166/24
      #routes:
      #  - to: default
      #    via: 192.168.3.1
      #nameservers:
      #  addresses: [192.168.3.1, 8.8.8.8]
      parameters:
        stp: false
EOF
	chmod 600 "${SDCARD}/etc/netplan/10-dsa-MV88E6XXX-br0.yaml"
	fi

	return 0
}
