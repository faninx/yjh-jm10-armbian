# @description Rockchip RK3588 vendor 6.1 acceleration stack for YJH-JM10.

function extension_prepare_config__jm10_vendor_bsp() {
	[[ "${BOARD}" == "yjh-jm10-3588" && "${BRANCH}" == "vendor" ]] ||
		exit_with_error "JM10 BSP requires BOARD=yjh-jm10-3588 BRANCH=vendor"
	EXTRA_IMAGE_SUFFIXES+=("-bsp")
	add_packages_to_image libdrm2 libstdc++6 libegl1 libgles2 libvulkan1 ocl-icd-libopencl1 \
		mesa-utils vulkan-tools clinfo v4l-utils
}

# RGA2 requires buffers allocated from the standard DMA32 heaps.
function custom_kernel_config__jm10_vendor_bsp_dma32() {
	opts_y+=("DMABUF_HEAPS_SYSTEM_DMA32")
}

# The Mali userspace requires the vendor KMD, including on desktop builds.
function extension_finish_config__jm10_vendor_bsp() {
	local overlay overlay_list="${DEFAULT_OVERLAYS:-}"
	local -a overlays=()
	for overlay in ${overlay_list//,/ }; do
		[[ "${overlay}" == "panthor-gpu" || "${overlay}" == "rockchip-rk3588-panthor-gpu" ]] && continue
		overlays+=("${overlay}")
	done
	DEFAULT_OVERLAYS="${overlays[*]}"
	return 0
}

function jm10_vendor_bsp_download() {
	local name="$1" url="$2" checksum="$3"
	local path="${SRC}/cache/jm10-vendor-bsp/${name}"
	mkdir -p "${path%/*}"
	if ! printf '%s  %s\n' "${checksum}" "${path}" | sha256sum --check --quiet - 2>/dev/null; then
		local temporary
		temporary=$(mktemp "${path}.XXXXXX")
		run_host_command_logged curl --fail --silent --show-error --location --retry 3 --max-time 300 -o "${temporary}" "${url}"
		printf '%s  %s\n' "${checksum}" "${temporary}" | sha256sum --check --quiet - ||
			exit_with_error "Invalid checksum for ${name}"
		mv -f "${temporary}" "${path}"
	fi
}

function jm10_vendor_bsp_install_rknn_lite() {
	local cache_dir="$1" rknn_source="$2" python_tag wheel checksum
	python_tag=$(chroot "${SDCARD}" python3 -c 'import sys; print(f"cp{sys.version_info.major}{sys.version_info.minor}")')
	case "${python_tag}" in
		cp310) checksum="57a5a1f967ff88a1f933abc15a64cf11db37fb406c00cb610f20a566ec231161" ;;
		cp311) checksum="1f1ef5df21d0abf9c8d6d582e21fb8226c2f7ffc17d7744cd18260a7343d503f" ;;
		cp312) checksum="5cea0e6ff6e52974debf21719b4499803b5ab62550107274e709846531bf53e1" ;;
		*)
			display_alert "RKNN Toolkit-Lite2" "No official wheel for ${python_tag}; C/C++ runtime installed" "info"
			return 0
			;;
	esac
	wheel="rknn_toolkit_lite2-2.5.0-${python_tag}-${python_tag}-manylinux_2_17_aarch64.manylinux2014_aarch64.whl"
	jm10_vendor_bsp_download "${wheel}" "${rknn_source}/rknn-toolkit-lite2/packages/${wheel}" "${checksum}"
	chroot_sdcard_apt_get_install python3-venv python3-numpy python3-psutil python3-ruamel.yaml
	cp "${cache_dir}/${wheel}" "${SDCARD}/tmp/jm10-vendor-bsp/"
	chroot_sdcard python3 -m venv --system-site-packages /opt/jm10-rknn
	chroot_sdcard /opt/jm10-rknn/bin/python -m pip install --no-index --no-deps "/tmp/jm10-vendor-bsp/${wheel}"
	chroot_sdcard "/opt/jm10-rknn/bin/python -c 'from rknnlite.api import RKNNLite'"
}

function pre_customize_image__jm10_vendor_bsp() {
	local cache_dir="${SRC}/cache/jm10-vendor-bsp"
	local work_dir="${SDCARD}/tmp/jm10-vendor-bsp"
	local mali_deb="libmali-valhall-g610-g29p1_1.10-1+rk2_arm64.deb"
	local rknn_source="https://raw.githubusercontent.com/airockchip/rknn-toolkit2/2c723177a94fac65cbc036d722907ddbc91980cf"
	local rknn_api="${rknn_source}/rknpu2/runtime/Linux/librknn_api"
	local ffmpeg_commit="9f4b3ed30399f2fb84579c4597482940638e0442"
	local ffmpeg_archive="ffmpeg-rockchip-${ffmpeg_commit}.tar.gz"
	local header

	jm10_vendor_bsp_download "${mali_deb}" \
		"https://github.com/ginkage/libmali-rockchip/releases/download/v1.10-1%2Brk2-0672895/libmali-valhall-g610-g29p1_1.10-1%2Brk2_arm64.deb" \
		"5ffc31f41e852dd152462066264f847b0d99f7e69cc3286a3b57d68b9fc7d71a"
	jm10_vendor_bsp_download mpp-1.1.0.tar.gz \
		"https://codeload.github.com/rockchip-linux/mpp/tar.gz/c08762ebfadeb4e986d2fed993bc7a54862d3ebe" \
		"82da3d7ea5926021d48fcaf56cde2e6cb39c3eaad11e06f3cf2a9bfbb3133852"
	jm10_vendor_bsp_download librga-1.10.6.tar.gz \
		"https://codeload.github.com/airockchip/librga/tar.gz/2b32edcb97b601b25683e2941d888c8515da6d55" \
		"614280517e8c06bac350234f6fe3ec68a15ab1394dc964202ddeae955aef1cbd"
	jm10_vendor_bsp_download librknnrt-2.5.0.so "${rknn_api}/aarch64/librknnrt.so" \
		"4b6cc575bedf8952b13db4b1190fa3b3d2ac213f00be774ff6ccd19d651970c0"
	jm10_vendor_bsp_download rknn_api.h "${rknn_api}/include/rknn_api.h" \
		"2d4160cd868efd7b83a72587e411c16d6972da5876e067bd73665cea778ce666"
	jm10_vendor_bsp_download rknn_custom_op.h "${rknn_api}/include/rknn_custom_op.h" \
		"af5983da0ca244ca31dc3162aa683322b0285531196c7a770f29cd2e3b8ccaa6"
	jm10_vendor_bsp_download rknn_matmul_api.h "${rknn_api}/include/rknn_matmul_api.h" \
		"aaadd9a7118de30a06b222996b6731db77095d00f5931a7a98c83a67f14a4d42"
	jm10_vendor_bsp_download rknn-LICENSE "${rknn_source}/LICENSE" \
		"d005b4a9a787ac1023fc7d353d9f263047e892b4edb9207303915e4a29b93c8e"
	jm10_vendor_bsp_download "${ffmpeg_archive}" "https://codeload.github.com/nyanmisaka/ffmpeg-rockchip/tar.gz/${ffmpeg_commit}" \
		"a05040569bbf2515a8a2a400c632cd6d4b4e638265d258a6b2a138fd47d0d7d9"

	install -d "${work_dir}/mpp" "${work_dir}/rga" "${work_dir}/ffmpeg"
	cp "${cache_dir}/${mali_deb}" "${work_dir}/"
	display_alert "JM10 BSP" "Installing Mali G610 g29p1" "info"
	chroot_sdcard_apt_get_install "/tmp/jm10-vendor-bsp/${mali_deb}"
	# Discover the packaged GBM, Vulkan and OpenCL wrappers via the dynamic linker.
	printf '%s\n' '/usr/lib/aarch64-linux-gnu/mali' > "${SDCARD}/etc/ld.so.conf.d/00-jm10-mali.conf"

	display_alert "JM10 BSP" "Installing RGA 1.10.6 and RKNN Runtime 2.5.0" "info"
	tar -xzf "${cache_dir}/librga-1.10.6.tar.gz" -C "${work_dir}/rga" --strip-components=1
	install -D -m 755 "${work_dir}/rga/libs/Linux/gcc-aarch64/librga.so" "${SDCARD}/usr/local/lib/librga.so"
	install -D -m 755 "${work_dir}/rga/tools/bin/Linux/gcc-aarch64/rgaImDemo" "${SDCARD}/usr/local/bin/rgaImDemo"
	install -d "${SDCARD}/usr/local/include/rga" "${SDCARD}/usr/local/lib/pkgconfig"
	install -m 644 "${work_dir}/rga/include/"*.h "${work_dir}/rga/include/"*.hpp "${SDCARD}/usr/local/include/rga/"
	cat > "${SDCARD}/usr/local/lib/pkgconfig/librga.pc" <<-'PC'
		prefix=/usr/local
		libdir=${prefix}/lib
		includedir=${prefix}/include
		Name: librga
		Description: Rockchip Raster Graphic Acceleration
		Version: 1.10.6
		Libs: -L${libdir} -lrga
		Cflags: -I${includedir} -I${includedir}/rga
	PC
	install -D -m 644 "${work_dir}/rga/COPYING" "${SDCARD}/usr/local/share/doc/jm10-vendor-bsp/RGA-COPYING"
	install -D -m 755 "${cache_dir}/librknnrt-2.5.0.so" "${SDCARD}/usr/local/lib/librknnrt.so"
	for header in rknn_api.h rknn_custom_op.h rknn_matmul_api.h; do
		install -D -m 644 "${cache_dir}/${header}" "${SDCARD}/usr/local/include/${header}"
	done
	install -D -m 644 "${cache_dir}/rknn-LICENSE" "${SDCARD}/usr/local/share/doc/jm10-vendor-bsp/RKNN-LICENSE"
	chroot_sdcard ldconfig
	jm10_vendor_bsp_install_rknn_lite "${cache_dir}" "${rknn_source}"

	# Build against the target distribution's libc, including when cross-building.
	local -a build_packages=(build-essential cmake pkg-config libdrm-dev)
	local -a mark_auto=()
	local manual_packages package jobs
	manual_packages=$(chroot "${SDCARD}" apt-mark showmanual)
	for package in "${build_packages[@]}"; do
		grep -Fxq "${package}" <<< "${manual_packages}" || mark_auto+=("${package}")
	done
	chroot_sdcard_apt_get_install "${build_packages[@]}"
	jobs=$(nproc)
	if (( jobs > 8 )); then jobs=8; fi

	display_alert "JM10 BSP" "Building Rockchip MPP 1.1.0" "info"
	tar -xzf "${cache_dir}/mpp-1.1.0.tar.gz" -C "${work_dir}/mpp" --strip-components=1
	chroot_sdcard cmake -S /tmp/jm10-vendor-bsp/mpp -B /tmp/jm10-vendor-bsp/mpp/build \
		-DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_TEST=ON
	chroot_sdcard cmake --build /tmp/jm10-vendor-bsp/mpp/build --parallel "${jobs}"
	chroot_sdcard cmake --install /tmp/jm10-vendor-bsp/mpp/build
	install -d "${SDCARD}/usr/local/share/doc/jm10-vendor-bsp/MPP-LICENSES"
	cp -a "${work_dir}/mpp/LICENSES/." "${SDCARD}/usr/local/share/doc/jm10-vendor-bsp/MPP-LICENSES/"
	chroot_sdcard ldconfig

	display_alert "JM10 BSP" "Building FFmpeg with RKMPP and RGA" "info"
	tar -xzf "${cache_dir}/${ffmpeg_archive}" -C "${work_dir}/ffmpeg" --strip-components=1
	chroot_sdcard "cd /tmp/jm10-vendor-bsp/ffmpeg && PKG_CONFIG_PATH=/usr/local/lib/pkgconfig ./configure \
		--prefix=/usr/local --disable-doc --disable-ffplay --disable-debug --disable-autodetect \
		--enable-gpl --enable-version3 --enable-libdrm --enable-rkmpp --enable-rkrga && make -j${jobs} ffmpeg ffprobe && \
		install -m 755 ffmpeg ffprobe /usr/local/bin/"
	install -D -m 644 "${work_dir}/ffmpeg/COPYING.GPLv3" "${SDCARD}/usr/local/share/doc/jm10-vendor-bsp/FFmpeg-COPYING"

	chroot_sdcard ldconfig
	chroot_sdcard "/usr/local/bin/ffmpeg -hide_banner -decoders | grep -E 'h264_rkmpp|hevc_rkmpp|av1_rkmpp'"
	chroot_sdcard "/usr/local/bin/ffmpeg -hide_banner -encoders | grep -E 'h264_rkmpp|hevc_rkmpp'"
	chroot_sdcard "/usr/local/bin/ffmpeg -hide_banner -filters | grep rkrga"
	chroot_sdcard "python3 -c 'import ctypes; ctypes.CDLL(\"librknnrt.so\"); ctypes.CDLL(\"librga.so\"); ctypes.CDLL(\"librockchip_mpp.so.1\")'"
	chroot_sdcard "ldconfig -p | grep -E 'libMali(OpenCL|Vulkan)\\.so|libmali\\.so'"

	if (( ${#mark_auto[@]} > 0 )); then
		chroot_sdcard apt-mark auto "${mark_auto[@]}"
	fi
	rm -rf "${work_dir}"
}
