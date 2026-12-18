#!/usr/bin/env python3
"""Verify the JM10 edge GPU, NPU, JPEG decoder, RGA3, and boot regressions."""

import argparse
import base64
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile


# A locally generated 128x128, 4:2:0 baseline JPEG (uniform gray, value 128).
JPEG_SAMPLE = """
/9j/4AAQSkZJRgABAQAASABIAAD/wAARCACAAIADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAA
AAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKB
kaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZn
aGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT
1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcI
CQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAV
YnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6
goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk
5ebn6Onq8vP09fb3+Pn6/9sAQwACAgICAgIDAgIDBAMDAwQFBAQEBAUHBQUFBQUHCAcHBwcHBwgI
CAgICAgICgoKCgoKCwsLCwsNDQ0NDQ0NDQ0N/9sAQwECAgIDAwMGAwMGDQkHCQ0NDQ0NDQ0NDQ0N
DQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0N/90ABAAI/9oADAMBAAIRAxEA
PwAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKAP/QKKKKACiiigAooooAKKKKACiiigAo
oooAKKKKACiiigD/0SiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA/9IooooAKKKKACii
igAooooAKKKKACiiigAooooAKKKKAP/TKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigD/
1CiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA/9UooooAKKKKACiiigAooooAKKKKACii
igAooooAKKKKAP/WKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigD/2Q==
"""

RESULTS = {"PASS": 0, "FAIL": 0, "SKIP": 0}


def report(status, title, detail=""):
    RESULTS[status] += 1
    print(f"[{status}] {title} {detail}", flush=True)


def check(condition, title, detail=""):
    report("PASS" if condition else "FAIL", title, detail)


def read_text(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def run(*command, timeout=30):
    try:
        result = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=timeout, check=False,
        )
        return result.returncode, result.stdout.strip()
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        return 124, f"{command[0]} 超时（{timeout} 秒）\n{output[-1500:]}"
    except OSError as error:
        return 1, str(error)


def bound_device(address, module):
    """Find a platform device and confirm that its expected driver is bound."""
    for device in Path("/sys/bus/platform/devices").glob(f"{address}.*"):
        driver = device / "driver"
        if driver.is_symlink():
            name = driver.resolve().name
            module_link = driver / "module"
            actual = module_link.resolve().name if module_link.is_symlink() else name
            if actual.replace("-", "_") == module:
                report("PASS", f"{address} 驱动绑定", name)
                return device.resolve()
            report("FAIL", f"{address} 驱动绑定", f"实际驱动 {name}，预期 {module}")
            return None
    report("FAIL", f"{address} 驱动绑定", "未发现已绑定设备")
    return None


def video_device(platform_device):
    if platform_device is not None:
        for entry in Path("/sys/class/video4linux").glob("video*"):
            node = Path("/dev") / entry.name
            if platform_device in entry.resolve().parents and node.is_char_device():
                return node
    return None


def test_gpu(work):
    gpu = bound_device("fb000000", "panthor")
    devices = [Path("/dev/dri") / entry.name
               for entry in Path("/sys/class/drm").glob("renderD*")
               if gpu is not None and gpu in entry.resolve().parents]
    check(any(device.is_char_device() for device in devices), "GPU 渲染设备",
          " ".join(map(str, devices)) or "缺失")

    if shutil.which("eglinfo"):
        _, output = run("env", f"XDG_RUNTIME_DIR={work}", "eglinfo", "-B")
        # The headless image can also report unavailable display platforms.
        renderers = [line.strip() for line in output.splitlines()
                     if "renderer" in line.lower() and "mali-g610" in line.lower()]
        check(bool(renderers), "Mesa OpenGL / OpenGL ES",
              "\n".join(renderers) if renderers else output[-1500:])
    else:
        report("SKIP", "Mesa OpenGL / OpenGL ES", "缺少 mesa-utils")

    if shutil.which("vulkaninfo"):
        code, output = run("env", f"XDG_RUNTIME_DIR={work}", "vulkaninfo", "--summary")
        gpu_names = re.findall(r"(?im)^\s*deviceName\s*=\s*(.*)$", output)
        drivers = re.findall(r"(?im)^\s*driverName\s*=\s*(.*)$", output)
        check(code == 0 and any("mali-g610" in name.lower() for name in gpu_names)
              and any("panvk" in driver.lower() for driver in drivers), "Mesa Vulkan",
              ", ".join(gpu_names + drivers) or output[-1500:])
    else:
        report("SKIP", "Mesa Vulkan", "缺少 vulkan-tools")

    if shutil.which("clinfo"):
        code, output = run("env", "RUSTICL_ENABLE=panfrost", "clinfo", "-l")
        check(code == 0 and "mali-g610" in output.lower(), "Mesa OpenCL", output)
    else:
        report("SKIP", "Mesa OpenCL", "缺少 clinfo")


def test_nv12(device, title, source, output, width, height, expected_luma,
              source_format, source_size, framed=False):
    if device is None:
        report("SKIP", title, "视频设备未注册")
        return
    if not shutil.which("v4l2-ctl"):
        report("SKIP", title, "缺少 v4l-utils")
        return

    # The driver receives a single-plane NV12 capture buffer.
    input_option = "--stream-from-hdr" if framed else "--stream-from"
    format_queries = () if framed else ("--get-fmt-video-out", "--get-fmt-video")
    code, message = run(
        "v4l2-ctl", "-d", str(device),
        f"--set-fmt-video-out=width={source_size},height={source_size},pixelformat={source_format}",
        f"--set-fmt-video=width={width},height={height},pixelformat=NV12",
        *format_queries,
        "--stream-out-mmap=3", "--stream-mmap=3", "--stream-count=1", "--stream-loop",
        "--stream-poll", f"{input_option}={source}", f"--stream-to={output}",
        timeout=20,
    )
    if code or not output.is_file():
        report("FAIL", title, f"{device}: {message or '没有输出帧'}")
        return

    data = output.read_bytes()
    luma_size = width * height
    expected_size = luma_size * 3 // 2
    # Allow small rounding differences in the decoded or scaled pixels.
    correct = (len(data) == expected_size
               and all(abs(value - expected_luma) <= 2 for value in data[:luma_size])
               and all(abs(value - 128) <= 2 for value in data[luma_size:]))
    check(correct, title, f"{device}, {source_size}x{source_size} -> {width}x{height}，"
          f"输出 {len(data)}/{expected_size} 字节，"
          + ("像素核对正常" if correct else "尺寸或像素不符"))
    if not correct and message:
        print(message)


def test_media(work):
    jpeg = video_device(bound_device("fdb90000", "rockchip_jpegd"))
    rga_devices = [video_device(bound_device("fdb60000", "rockchip_rga"))]
    core1 = Path("/sys/bus/platform/devices/fdb70000.rga")
    _, kernel_log = run("dmesg", "--color=never", "-s", "1048576")
    # The upstream driver deliberately skips additional identical cores.
    if (core1.exists() and not (core1 / "driver").is_symlink()
            and "fdb70000.rga: missing multi-core support, ignoring this instance" in kernel_log):
        report("SKIP", "RGA3 core1", "当前内核驱动尚未实现多核调度")
    else:
        rga_devices.append(video_device(bound_device("fdb70000", "rockchip_rga")))
    check(jpeg is not None, "独立 JPEG 视频节点", str(jpeg or "缺失"))
    for index, device in enumerate(rga_devices):
        check(device is not None, f"RGA3 core{index} 视频节点", str(device or "缺失"))

    # v4l2-ctl accepts framed compressed input with a big-endian size header.
    jpeg_data = base64.b64decode(JPEG_SAMPLE)
    jpeg_input = work / "gray.v4l2"
    jpeg_input.write_bytes(struct.pack(">II", 0x72646856, len(jpeg_data)) + jpeg_data)
    test_nv12(jpeg, "JPEG 硬件解码", jpeg_input, work / "jpeg.nv12",
              128, 128, 128, "JPEG", 128, framed=True)

    # RGA3 requires input and output dimensions of at least 128x128.
    rga_input = work / "rga-in.nv12"
    rga_input.write_bytes(bytes([96]) * (256 * 256) + bytes([128]) * (256 * 256 // 2))
    for index, device in enumerate(rga_devices):
        test_nv12(device, f"RGA3 core{index} 硬件缩放", rga_input,
                  work / f"rga-{index}.nv12", 128, 128, 96, "NV12", 256)


def test_video_decoding(work):
    if not all(shutil.which(tool) for tool in ("ffmpeg", "gst-launch-1.0", "gst-inspect-1.0")):
        report("SKIP", "VPU 视频硬件解码", "缺少 FFmpeg 或 GStreamer")
        return

    _, version = run("gst-launch-1.0", "--version")
    print(version.splitlines()[0] if version else "GStreamer 版本未知")
    match = re.search(r"GStreamer (\d+)\.(\d+)", version, re.I)
    hevc_controls = match and tuple(map(int, match.groups())) >= (1, 28)
    codecs = (
        ("H.264", "libx264", "h264parse", "v4l2slh264dec", ("-preset", "ultrafast")),
        ("H.265", "libx265", "h265parse", "v4l2slh265dec",
         ("-preset", "ultrafast", "-x265-params", "pools=1:frame-threads=1:log-level=error")),
        ("AV1", "libaom-av1", "av1parse", "v4l2slav1dec", ("-cpu-used", "8")),
    )
    for codec, encoder, parser, decoder, options in codecs:
        title = f"VPU {codec} 硬件解码"
        if codec == "H.265" and not hevc_controls:
            report("SKIP", title, "Rockchip HEVC controls 需要 GStreamer 1.28 或兼容回移")
            continue
        code, message = run("gst-inspect-1.0", decoder)
        if code:
            report("FAIL", title, f"{decoder} 未注册：{message}")
            continue
        source = work / f"{encoder}.mkv"
        raw = work / f"{encoder}.raw"
        code, message = run(
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
            "testsrc2=size=256x256:rate=5", "-frames:v", "3", "-pix_fmt", "yuv420p",
            "-c:v", encoder, "-threads", "2", *options, str(source), timeout=30,
        )
        if code:
            report("SKIP", title, f"测试视频生成失败：{message}")
            continue
        code, message = run(
            "gst-launch-1.0", "-q", "filesrc", f"location={source}", "!", "matroskademux",
            "!", parser, "!", decoder, "!", "filesink", f"location={raw}", timeout=30,
        )
        size = raw.stat().st_size if raw.is_file() else 0
        check(code == 0 and size >= 256 * 256 * 3 // 2 * 3, title,
              f"{decoder}，输出 {size} 字节" + (f"\n{message}" if message else ""))


INFERENCE = r"""
import sys
try:
    import numpy as np
    try:
        from ai_edge_litert.interpreter import Interpreter, OpResolverType, load_delegate
    except ImportError:
        try:
            from tflite_runtime.interpreter import Interpreter, OpResolverType, load_delegate
        except ImportError:
            from tensorflow.lite.python.interpreter import Interpreter, OpResolverType, load_delegate
except ImportError as error:
    print(error)
    sys.exit(3)

def make_test_model():
    # A small, deterministic UINT8 convolution for an offline NPU smoke test.
    import flatbuffers
    from ai_edge_litert import schema_py_generated as schema

    def tensor(name, shape, dtype, buffer_index, scale, zero_point):
        value = schema.TensorT()
        value.name = name
        value.shape = shape
        value.type = dtype
        value.buffer = buffer_index
        value.hasRank = True
        value.quantization = schema.QuantizationParametersT()
        value.quantization.scale = [scale]
        value.quantization.zeroPoint = [zero_point]
        return value

    weights = schema.BufferT()
    weights.data = np.asarray([(i % 5) + 126 for i in range(8 * 3 * 3 * 8)], dtype=np.uint8)
    bias = schema.BufferT()
    bias.data = np.zeros(8, dtype=np.int32).view(np.uint8)
    graph = schema.SubGraphT()
    graph.name = "jm10_test"
    graph.tensors = [
        tensor("input", [1, 16, 16, 8], schema.TensorType.UINT8, 0, 0.01, 128),
        tensor("weights", [8, 3, 3, 8], schema.TensorType.UINT8, 1, 0.02, 128),
        tensor("bias", [8], schema.TensorType.INT32, 2, 0.0002, 0),
        tensor("output", [1, 16, 16, 8], schema.TensorType.UINT8, 0, 0.02, 128),
    ]
    graph.inputs = [0]
    graph.outputs = [3]
    op = schema.OperatorT()
    op.opcodeIndex = 0
    op.inputs = [0, 1, 2]
    op.outputs = [3]
    op.builtinOptionsType = schema.BuiltinOptions.Conv2DOptions
    op.builtinOptions = schema.Conv2DOptionsT()
    op.builtinOptions.padding = schema.Padding.SAME
    op.builtinOptions.strideW = 1
    op.builtinOptions.strideH = 1
    op.builtinOptions.dilationWFactor = 1
    op.builtinOptions.dilationHFactor = 1
    op.builtinOptions.fusedActivationFunction = schema.ActivationFunctionType.NONE
    graph.operators = [op]
    opcode = schema.OperatorCodeT()
    opcode.builtinCode = schema.BuiltinOperator.CONV_2D
    opcode.deprecatedBuiltinCode = schema.BuiltinOperator.CONV_2D
    opcode.version = 1
    model = schema.ModelT()
    model.version = 3
    model.description = "JM10 UINT8 convolution"
    model.operatorCodes = [opcode]
    model.subgraphs = [graph]
    model.buffers = [schema.BufferT(), weights, bias]
    builder = flatbuffers.Builder(1024)
    builder.Finish(model.Pack(builder), file_identifier=b"TFL3")
    return bytes(builder.Output())

options = dict(experimental_op_resolver_type=OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES)
if sys.argv[1]:
    options["model_path"] = sys.argv[1]
else:
    try:
        options["model_content"] = make_test_model()
    except ImportError as error:
        print(error)
        sys.exit(3)
cpu = Interpreter(**options)
cpu.allocate_tensors()
delegate = load_delegate(sys.argv[2])
npu = Interpreter(**options, experimental_delegates=[delegate])
npu.allocate_tensors()

rng = np.random.default_rng(42)
for cpu_input, npu_input in zip(cpu.get_input_details(), npu.get_input_details()):
    dtype = cpu_input['dtype']
    shape = cpu_input['shape']
    if np.issubdtype(dtype, np.integer):
        # Keep random inputs in the usual image quantization range.
        info = np.iinfo(dtype)
        sample = rng.integers(max(info.min, -128), min(info.max, 255) + 1,
                              size=shape, dtype=dtype)
    else:
        sample = rng.random(shape).astype(dtype)
    cpu.set_tensor(cpu_input['index'], sample)
    npu.set_tensor(npu_input['index'], sample)
cpu.invoke()
npu.invoke()
for cpu_out, npu_out in zip(cpu.get_output_details(), npu.get_output_details()):
    expected = cpu.get_tensor(cpu_out['index'])
    actual = npu.get_tensor(npu_out['index'])
    assert np.isfinite(actual).all(), 'non-finite inference output'
    tolerance = 2 if np.issubdtype(actual.dtype, np.integer) else 0.001
    np.testing.assert_allclose(actual.astype(np.float64), expected.astype(np.float64),
                               atol=tolerance, rtol=0.01)
    print('CPU/NPU output compared:', actual.shape, actual.dtype)
"""


def test_npu(work, model, delegate):
    for address in ("fdab0000", "fdac0000", "fdad0000"):
        bound_device(address, "rocket")
    devices = sorted(node for node in Path("/dev/accel").glob("accel*")
                     if node.is_char_device())
    check(bool(devices), "NPU 加速设备", " ".join(map(str, devices)) or "缺失")
    for device in devices:
        try:
            fd = os.open(device, os.O_RDWR)
            os.close(fd)
            report("PASS", "NPU 设备访问", str(device))
        except OSError as error:
            report("FAIL", "NPU 设备访问", str(error))
    runtime = Path("/opt/jm10-npu/bin/python3")
    if not delegate:
        delegate = Path("/usr/lib/teflon/libteflon.so")
    if not delegate.is_file():
        report("SKIP", "NPU 实际推理", "缺少 libteflon.so")
        return
    if not devices:
        report("SKIP", "NPU 实际推理", "加速设备缺失")
        return
    if not shutil.which("strace"):
        report("SKIP", "NPU 实际推理", "缺少 strace，无法确认硬件提交")
        return

    trace = work / "rocket.trace"
    model_path = str(Path(model).resolve()) if model else ""
    delegate_path = str(Path(delegate).resolve())
    code, message = run(
        "strace", "-ff", "-y", "-e", "trace=ioctl", "-o", str(trace),
        str(runtime) if runtime.is_file() else sys.executable,
        "-c", INFERENCE, model_path, delegate_path, timeout=120,
    )
    if code == 3:
        report("SKIP", "NPU 实际推理", f"缺少 TensorFlow Lite 或 NumPy：{message}")
        return
    if code:
        report("FAIL", "NPU 实际推理", message)
        return

    # RK3588 Rocket UAPI: DRM_IOW('d', 0x41, struct drm_rocket_submit[24]).
    submit = re.compile(r"DRM_IOCTL_ROCKET_SUBMIT|0x40186441|"
                        r"_IOC\(_IOC_WRITE,\s*0x64,\s*0x41,\s*0x18\)")
    jobs = sum(1 for log in work.glob("rocket.trace*")
               for line in read_text(log).splitlines()
               if "/dev/accel/accel" in line and submit.search(line)
               and re.search(r"= 0\s*$", line))
    check(jobs > 0, "NPU 实际推理", f"硬件提交 {jobs} 次，CPU/NPU 输出比较通过\n{message}")


def test_storage():
    code, root = run("findmnt", "-nro", "SOURCE,FSTYPE,OPTIONS", "/")
    if code or len(root.split()) != 3:
        report("FAIL", "根文件系统状态", root)
        return
    source, filesystem, options = root.split()
    flags = options.split(",")
    check(Path(source).resolve().name == "mmcblk0p1" and filesystem == "ext4"
          and "rw" in flags and not {"ro", "emergency_ro"}.intersection(flags),
          "eMMC 根文件系统可写", root)

    _, disk = run("lsblk", "-bdno", "SIZE", "/dev/mmcblk0")
    _, partition = run("lsblk", "-bdno", "SIZE", source)
    if disk.isdigit() and partition.isdigit() and int(disk) and int(partition):
        stats = os.statvfs("/")
        filesystem_size = stats.f_blocks * stats.f_frsize
        # Allow space for the bootloader, GPT, and ext4 metadata.
        check(int(partition) / int(disk) >= 0.9 and filesystem_size / int(partition) >= 0.9,
              "首次扩容", f"eMMC {int(disk) / 2**30:.2f} GiB，"
              f"分区 {int(partition) / 2**30:.2f} GiB，ext4 {filesystem_size / 2**30:.2f} GiB")
    else:
        report("FAIL", "首次扩容", "无法读取 eMMC 或分区容量")

    code, result = run("systemctl", "show", "armbian-resize-filesystem.service",
                       "-p", "Result", "-p", "ExecMainStatus")
    if code == 0:
        properties = dict(line.split("=", 1) for line in result.splitlines() if "=" in line)
        check(properties.get("Result") == "success" and properties.get("ExecMainStatus") == "0",
              "扩容服务状态", result.replace("\n", ", "))
    else:
        report("SKIP", "扩容服务状态", result)
    _, journal = run("journalctl", "-b", "-u", "armbian-resize-filesystem.service",
                     "--no-pager", "-n", "10")
    if journal:
        print(journal)


def test_fan_and_audio():
    thermal = ""
    for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
        if read_text(zone / "type") == "package-thermal":
            thermal = read_text(zone / "temp")
            break
    check(thermal.isdigit(), "CPU 温度", f"{int(thermal) / 1000:.1f} °C" if thermal.isdigit() else "缺失")
    for fan in Path("/sys/class/thermal").glob("cooling_device*"):
        if read_text(fan / "type") == "pwm-fan":
            current, maximum = read_text(fan / "cur_state"), read_text(fan / "max_state")
            check(current.isdigit() and maximum == "5" and 0 <= int(current) <= 5,
                  "PWM 风扇温控", f"当前 {current} / 最大 {maximum}；实际转动需观察")
            break
    else:
        report("FAIL", "PWM 风扇温控", "设备缺失")
    cards = read_text("/proc/asound/cards")
    check("rt5651" in cards.lower(), "RT5651 声卡注册", cards or "缺失")


def test_wireless():
    if shutil.which("bluetoothctl"):
        code, output = run("bluetoothctl", "list")
        if code == 0 and "Controller " in output:
            report("PASS", "BlueZ 蓝牙控制器", output)
        else:
            report("SKIP", "BlueZ 蓝牙控制器", output or "未发现控制器，待核对无线模块")
    else:
        report("SKIP", "BlueZ 蓝牙控制器", "缺少 bluez")

    wifi_devices = [
        device for device in Path("/sys/bus/pci/devices").glob("*")
        if read_text(device / "vendor") == "0x14e4" and read_text(device / "device") == "0x449d"
    ]
    check(wifi_devices, "AP6275P PCIe 设备",
          ",".join(device.name for device in wifi_devices) or "未发现 14e4:449d 设备")

    dt_devices = [
        device for device in wifi_devices
        if "pci14e4,449d" in read_text(device / "of_node/compatible").split("\0")
        and "lpo" in read_text(device / "of_node/clock-names").split("\0")
    ]
    check(dt_devices, "AP6275P 设备树节点",
          ",".join(device.name for device in dt_devices) or "未找到 PCIe Wi-Fi 节点或 LPO 时钟")

    bound = [
        device for device in wifi_devices
        if (device / "driver").is_symlink() and (device / "driver").resolve().name == "brcmfmac"
    ]
    check(bound, "brcmfmac 驱动绑定",
          ",".join(device.name for device in bound) or "驱动未绑定 AP6275P")

    bound_paths = {device.resolve() for device in bound}
    interfaces = [
        interface.name for interface in Path("/sys/class/net").glob("*")
        if (interface / "device").resolve() in bound_paths
    ]
    check(interfaces, "Wi-Fi 接口注册", ",".join(interfaces) or "未发现 AP6275P 无线接口")

    if shutil.which("iw") and interfaces:
        code, output = run("iw", "dev")
        registered = re.findall(r"(?m)^\s*Interface\s+(\S+)\s*$", output)
        check(code == 0 and bool(set(interfaces).intersection(registered)),
              "iw 无线接口", output or "无输出")


def test_kernel_log():
    code, log = run("dmesg", "--color=never", "-s", "1048576")
    if code:
        report("SKIP", "内核日志检查", log)
        return
    mode = re.search(r"mmc0: new .*MMC card.*", log, re.I)
    ios = read_text("/sys/kernel/debug/mmc0/ios")
    timing = next((line for line in ios.splitlines() if "timing spec:" in line), "")
    if timing:
        check("hs400 enhanced strobe" in timing.lower(), "HS400 Enhanced Strobe", timing)
    elif mode:
        check("hs400 enhanced strobe" in mode.group().lower(), "HS400 Enhanced Strobe", mode.group())
    else:
        report("SKIP", "HS400 Enhanced Strobe", "启动日志已缺失，debugfs 也无时序信息")
    for title, pattern in (
        ("eMMC / ext4 错误", r"EXT4-fs error|JBD2:.*(?:error|abort)|I/O error|Remounting filesystem read-only|mmc0:.*(?:timeout|error)"),
        ("RT5651 IRQ 错误", r"rt5651.*(?:request_irq|Failed to request IRQ)"),
        ("NPU / 图像加速错误", r"(?:rocket|rkjpegd|jpegd|rockchip-rga).*\b(?:error|failed|timeout|fault)\b|iommu.*page fault"),
    ):
        matches = [line for line in log.splitlines() if re.search(pattern, line, re.I)]
        check(not matches, title, "\n".join(matches) if matches else "当前日志无匹配错误")


def main():
    parser = argparse.ArgumentParser(description="JM10 edge 硬件验证")
    parser.add_argument("--model", type=Path, help="可选的量化 TFLite 模型，默认使用内置测试模型")
    parser.add_argument("--delegate", type=Path, help="可选的 libteflon.so 路径")
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() != 0:
        parser.exit(1, "请在 JM10 上使用 sudo python3 verify-jm10.py 运行。\n")
    for path in (args.model, args.delegate):
        if path and not path.is_file():
            parser.error(f"文件不存在：{path}")

    print(f"JM10 验证，内核 {os.uname().release}")
    with tempfile.TemporaryDirectory(prefix="jm10-verify-") as directory:
        work = Path(directory)
        test_gpu(work)
        test_npu(work, args.model, args.delegate)
        test_media(work)
        test_video_decoding(work)
        test_storage()
        test_fan_and_audio()
        test_wireless()
        test_kernel_log()
    print("\n汇总 " + "  ".join(f"{key}={value}" for key, value in RESULTS.items()))
    print("PASS 为当前测试通过，FAIL 为异常，SKIP 为尚未完成验证。")
    return 1 if RESULTS["FAIL"] else 2 if RESULTS["SKIP"] else 0


if __name__ == "__main__":
    sys.exit(main())
