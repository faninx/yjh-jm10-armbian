#!/usr/bin/env python3
"""Run hardware acceleration tests on the JM10 Rockchip vendor 6.1 BSP."""

import argparse
import base64
import ctypes as ct
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request


RESULTS = {"PASS": 0, "FAIL": 0, "SKIP": 0}
WIDTH = HEIGHT = 256
FRAMES = 3
RKNN_DEMO = (
    "https://raw.githubusercontent.com/airockchip/rknn-toolkit2/"
    "2c723177a94fac65cbc036d722907ddbc91980cf/"
    "rknpu2/examples/rknn_mobilenet_demo/model/"
)
RKNN_ASSETS = {
    "mobilenet_v1.rknn": ("RK3588/mobilenet_v1.rknn", 4693865,
                          "381dae3b7038a98b10f6ec9dcdbb094a49247341856fb294e692ef518218fcfb"),
    "dog_224x224.jpg": ("dog_224x224.jpg", 18889,
                        "c350299c6283d5f62fecf1f845b6b3be9aafec8dff528ca09a129990f0a584b0"),
}

# Software-encoded three-frame, 256x256, 8-bit 4:2:0 streams.
VIDEO_FIXTURES = {
    "h264": """
AAAAAWdCwAvcEAhoQAAAAwBAAAADAoPFCuAAAAABaM4DvIAAAAEGBf//P9xF6b3m2Ui3lizYINkj
7u94MjY0IC0gY29yZSAxNjUgLSBILjI2NC9NUEVHLTQgQVZDIGNvZGVjIC0gQ29weWxlZnQgMjAw
My0yMDI1IC0gaHR0cDovL3d3dy52aWRlb2xhbi5vcmcveDI2NC5odG1sIC0gb3B0aW9uczogY2Fi
YWM9MCByZWY9MSBkZWJsb2NrPTA6MDowIGFuYWx5c2U9MDowIG1lPWRpYSBzdWJtZT0wIHBzeT0x
IHBzeV9yZD0xLjAwOjAuMDAgbWl4ZWRfcmVmPTAgbWVfcmFuZ2U9MTYgY2hyb21hX21lPTEgdHJl
bGxpcz0wIDh4OGRjdD0wIGNxbT0wIGRlYWR6b25lPTIxLDExIGZhc3RfcHNraXA9MSBjaHJvbWFf
cXBfb2Zmc2V0PTAgdGhyZWFkcz0yIGxvb2thaGVhZF90aHJlYWRzPTEgc2xpY2VkX3RocmVhZHM9
MCBucj0wIGRlY2ltYXRlPTEgaW50ZXJsYWNlZD0wIGJsdXJheV9jb21wYXQ9MCBjb25zdHJhaW5l
ZF9pbnRyYT0wIGJmcmFtZXM9MCB3ZWlnaHRwPTAga2V5aW50PTEga2V5aW50X21pbj0xIHNjZW5l
Y3V0PTAgaW50cmFfcmVmcmVzaD0wIHJjPWNyZiBtYnRyZWU9MCBjcmY9MTIuMCBxY29tcD0wLjYw
IHFwbWluPTAgcXBtYXg9NjkgcXBzdGVwPTQgaXBfcmF0aW89MS40MCBhcT0wAIAAAAFliIQ6EYoA
ArvxwABEBjgACH9JycnJycnJyYoAAnvScnJycnJydddddddddddddddddddddddddddddddddddd
dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd
dYoAAvvX3333333igACe9fffffffXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXgAAAAAFnQsAL
3BAIaEAAAAMAQAAAAwKDxQrgAAAAAWjOA7yAAAABZYiCAqhGKAAOAscAAR/Y4AAj+ScnJycnJycm
KAAMPknJycnJycnXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXVCgAD+9d3333333igADD5ffff
fffXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXgAAAAAWdCwAvcEAhoQAAAAwBAAAADAoPFCuAA
AAABaM4DvIAAAAFliIQKoRigADaDHAAEa+OAAI10nJycnJycnJigADD5JycnJycnJ11111111111
1111111111111111111111111111111111111111111111111111111111111111111111111111
11111111111111111111111111QoAA/vXd9999994oAAw+X33333311111111111111111111111
1111111111111111111111111111111111111111111111111111111111111111111111111111
11111111111114A=
""",
    "hevc": """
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
""",
    "ivf": """
REtJRgAAIABBVjAxAAEAAQUAAAABAAAA/////wAAAABGAAAAAAAAAAAAAAASAAoLAAAAA7//+bXy
AIAyNRAAhgAAAIAAAADryVs/wS4pYeBBUEHn+WS1KzrWnYkwbWFFKfFqFYM1/BjaEdiUBjvu6Wzo
RgAAAAEAAAAAAAAAEgAKCwAAAAO///m18gCAMjUQAIYAAACAAAAA68kZbIEsVcvf8IWB5/lktSs6
1p2JMG1hRSnxahWDNfwY2hHYlAY77uls6EYAAAACAAAAAAAAABIACgsAAAADv//5tfIAgDI1EACG
AAAAgAAAAOvI1REhRuTbhbZuHn+WS1KzrWnYkwbWFFKfFqFYM1/BjaEdiUBjvu6WzoA=
""",
}


class SkipTest(Exception):
    pass


def report(status, title, detail=""):
    RESULTS[status] += 1
    print(f"[{status}] {title} {detail}", flush=True)


def check(condition, title, detail=""):
    report("PASS" if condition else "FAIL", title, detail)


def read_text(path):
    try:
        return Path(path).read_text().strip().rstrip("\0")
    except OSError:
        return ""


def run(*command, timeout=60, env=None):
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", timeout=timeout, env=env)
        return result.returncode, result.stdout.strip()
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        return 124, f"{command[0]} 超时（{timeout} 秒）\n{output[-1500:]}"
    except OSError as error:
        return 1, str(error)


def require_command(*command, timeout=60, env=None):
    code, output = run(*command, timeout=timeout, env=env)
    if code:
        raise RuntimeError(f"退出码 {code}: {output[-3000:]}")
    return output


def execute_test(title, operation):
    try:
        report("PASS", title, operation())
    except SkipTest as error:
        report("SKIP", title, str(error))
    except (OSError, RuntimeError, ValueError) as error:
        report("FAIL", title, str(error))


def opencl_compute():
    """Dispatch integer vector addition to the ARM Mali OpenCL device."""
    cl = ct.CDLL("libOpenCL.so.1")
    handle, uint, uint64, size, integer = ct.c_void_p, ct.c_uint, ct.c_uint64, ct.c_size_t, ct.c_int
    hp, up, sp, ip = (ct.POINTER(t) for t in (handle, uint, size, integer))

    def api(name, result, *arguments):
        function = getattr(cl, name)
        function.restype = result
        function.argtypes = arguments
        return function

    platform_ids = api("clGetPlatformIDs", integer, uint, hp, up)
    device_ids = api("clGetDeviceIDs", integer, handle, uint64, uint, hp, up)
    device_info = api("clGetDeviceInfo", integer, handle, uint, size, handle, sp)
    create_context = api("clCreateContext", handle, handle, uint, hp, handle, handle, ip)
    create_queue = api("clCreateCommandQueue", handle, handle, handle, uint64, ip)
    create_program = api("clCreateProgramWithSource", handle, handle, uint,
                         ct.POINTER(ct.c_char_p), sp, ip)
    build_program = api("clBuildProgram", integer, handle, uint, hp, ct.c_char_p, handle, handle)
    build_info = api("clGetProgramBuildInfo", integer, handle, handle, uint, size, handle, sp)
    create_kernel = api("clCreateKernel", handle, handle, ct.c_char_p, ip)
    create_buffer = api("clCreateBuffer", handle, handle, uint64, size, handle, ip)
    set_arg = api("clSetKernelArg", integer, handle, uint, size, handle)
    enqueue = api("clEnqueueNDRangeKernel", integer, handle, handle, uint, sp, sp, sp, uint, hp, hp)
    read_buffer = api("clEnqueueReadBuffer", integer, handle, handle, uint, size, size, handle, uint, hp, hp)
    profile_event = api("clGetEventProfilingInfo", integer, handle, uint, size, handle, sp)

    def ok(code, name):
        if code != 0:
            raise RuntimeError(f"{name}: OpenCL error {code}")

    def info(device, param):
        length = size()
        ok(device_info(device, param, 0, None, ct.byref(length)), "clGetDeviceInfo")
        data = ct.create_string_buffer(length.value)
        ok(device_info(device, param, length, data, None), "clGetDeviceInfo")
        return data.value.decode(errors="replace")

    count = uint()
    ok(platform_ids(0, None, ct.byref(count)), "clGetPlatformIDs")
    platforms = (handle * count.value)()
    ok(platform_ids(count, platforms, None), "clGetPlatformIDs")
    device = None
    for platform in platforms:
        # CL_DEVICE_TYPE_GPU
        if device_ids(platform, 1 << 2, 0, None, ct.byref(count)) != 0 or not count.value:
            continue
        devices = (handle * count.value)()
        ok(device_ids(platform, 1 << 2, count, devices, None), "clGetDeviceIDs")
        for candidate in devices:
            name, vendor = info(candidate, 0x102B), info(candidate, 0x102C)
            if re.search(r"Mali.*G610", name, re.I) and "arm" in vendor.lower():
                device = handle(candidate)
                break
        if device is not None:
            break
    if device is None:
        raise RuntimeError("未识别到 ARM Mali-G610 OpenCL GPU")
    name = info(device, 0x102B)
    driver = info(device, 0x102D)
    error = integer()
    resources = []

    def own(value, release_name):
        ok(error.value, release_name.replace("Release", "Create"))
        if not value:
            raise RuntimeError(f"{release_name}: null object")
        resources.append((api(release_name, integer, handle), value))
        return value

    try:
        context = own(create_context(None, 1, ct.byref(device), None, None, ct.byref(error)), "clReleaseContext")
        queue = own(create_queue(context, device, 1 << 1, ct.byref(error)), "clReleaseCommandQueue")
        source = (ct.c_char_p * 1)(b"__kernel void add(__global const int *a, __global const int *b, "
                                   b"__global int *out) { size_t i=get_global_id(0); out[i]=a[i]+b[i]; }")
        program = own(create_program(context, 1, source, None, ct.byref(error)), "clReleaseProgram")
        code = build_program(program, 1, ct.byref(device), None, None, None)
        if code:
            length = size()
            build_info(program, device, 0x1183, 0, None, ct.byref(length))
            log = ct.create_string_buffer(max(length.value, 1))
            build_info(program, device, 0x1183, length, log, None)
            raise RuntimeError(f"OpenCL kernel 编译失败: {code} {log.value.decode(errors='replace')}")
        kernel = own(create_kernel(program, b"add", ct.byref(error)), "clReleaseKernel")
        elements = 65536
        array = integer * elements
        a = array(*(i % 251 for i in range(elements)))
        b = array(*(i * 17 % 509 - 128 for i in range(elements)))
        output = array()
        buffers = []
        for data in (a, b, output):
            flags = (1 << 2) | (1 << 5) if data is not output else (1 << 1)
            host = ct.cast(data, handle) if data is not output else None
            buffer = own(create_buffer(context, flags, ct.sizeof(data), host, ct.byref(error)), "clReleaseMemObject")
            buffers.append(handle(buffer))
        for index, buffer in enumerate(buffers):
            ok(set_arg(kernel, index, ct.sizeof(buffer), ct.byref(buffer)), "clSetKernelArg")
        global_size = size(elements)
        event = handle()
        ok(enqueue(queue, kernel, 1, None, ct.byref(global_size), None, 0, None, ct.byref(event)),
           "clEnqueueNDRangeKernel")
        resources.append((api("clReleaseEvent", integer, handle), event))
        ok(read_buffer(queue, buffers[2], 1, 0, ct.sizeof(output), ct.cast(output, handle), 0, None, None),
           "clEnqueueReadBuffer")
        if any(output[i] != a[i] + b[i] for i in range(elements)):
            raise RuntimeError("GPU 向量加法输出与 CPU 参考值不符")
        start, end = uint64(), uint64()
        timings = (profile_event(event, 0x1282, ct.sizeof(start), ct.byref(start), None),
                   profile_event(event, 0x1283, ct.sizeof(end), ct.byref(end), None))
        timing = f"，GPU kernel {((end.value - start.value) / 1000):.1f} µs" if timings == (0, 0) and end.value > start.value else ""
        return f"{name}，驱动 {driver}，{elements} 个整数结果正确{timing}"
    finally:
        for release, resource in reversed(resources):
            release(resource)


def test_gpu(work):
    check(Path("/dev/mali0").is_char_device(), "Mali GPU 设备", "/dev/mali0")
    execute_test("GPU OpenCL 实际计算", lambda: require_command(sys.executable, str(Path(__file__).resolve()),
                                                            "--opencl-worker", timeout=60))
    env = dict(os.environ, XDG_RUNTIME_DIR=str(work))
    if shutil.which("eglinfo"):
        _, output = run("eglinfo", "-B", env=env)
        renderers = [line.strip() for line in output.splitlines() if "renderer" in line.lower()]
        mali = [line for line in renderers if re.search(r"Mali.*G610", line, re.I)]
        if mali:
            report("PASS", "GPU EGL / OpenGL ES", "\n".join(mali))
        else:
            report("SKIP", "GPU EGL / OpenGL ES", "当前无可验证的 Mali EGL 渲染上下文")
    else:
        report("SKIP", "GPU EGL / OpenGL ES", "缺少 eglinfo")
    if shutil.which("vulkaninfo"):
        code, output = run("vulkaninfo", "--summary", env=env)
        names = re.findall(r"(?im)^\s*deviceName\s*=\s*(.*)$", output)
        check(code == 0 and any(re.search(r"Mali.*G610", name, re.I) for name in names),
              "GPU Vulkan 设备枚举", ", ".join(names) or output[-1500:])
    else:
        report("SKIP", "GPU Vulkan 设备枚举", "缺少 vulkaninfo")


def sample_video(width=WIDTH, height=HEIGHT):
    frames = []
    for frame in range(FRAMES):
        luma = bytes((44, 100, 156, 212)[2 * (row >= height // 2) + (col >= width // 2)] + frame * 5
                     for row in range(height) for col in range(width))
        chroma = bytes([96 + frame * 4, 160 - frame * 4]) * (width * height // 4)
        frames.append(luma + chroma)
    return b"".join(frames)


def compare_pixels(path, expected, max_mae=3.0, tolerance=12, max_bad_fraction=0.02):
    actual = path.read_bytes()
    if len(actual) != len(expected):
        raise RuntimeError(f"输出 {len(actual)}/{len(expected)} 字节，帧数或尺寸不符")
    total, bad = 0, 0
    for actual_byte, expected_byte in zip(actual, expected):
        difference = abs(actual_byte - expected_byte)
        total += difference
        bad += difference > tolerance
    mae, fraction = total / len(expected), bad / len(expected)
    if mae > max_mae or fraction > max_bad_fraction:
        raise RuntimeError(f"像素不符，MAE={mae:.2f}，误差>{tolerance} 占比={fraction:.2%}")
    return f"{len(actual)} 字节，MAE={mae:.2f}，像素核对正常"


def video_command(ffmpeg, *args):
    return require_command(ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-y", *args, timeout=90)


def test_video(work, ffmpeg):
    expected = sample_video()
    raw = work / "input.nv12"
    raw.write_bytes(expected)
    check(Path("/dev/mpp_service").is_char_device(), "VPU MPP 设备", "/dev/mpp_service")

    def decode(codec, source):
        output = work / f"{codec}-hardware.nv12"
        video_command(ffmpeg, "-hwaccel", "rkmpp", "-hwaccel_output_format", "drm_prime",
                      "-c:v", f"{codec}_rkmpp", "-afbc", "0", "-i", str(source),
                      "-an", "-vf", "hwdownload,format=nv12", "-pix_fmt", "nv12", "-f", "rawvideo", str(output))
        return compare_pixels(output, expected, max_mae=2.0, tolerance=8, max_bad_fraction=0.01)

    def encode(codec):
        stream = work / f"encoded-{codec}.mkv"
        video_command(ffmpeg, "-f", "rawvideo", "-pixel_format", "nv12", "-video_size", f"{WIDTH}x{HEIGHT}",
                      "-framerate", "5", "-i", str(raw), "-frames:v", str(FRAMES), "-an",
                      "-c:v", f"{codec}_rkmpp", "-g", "1", "-b:v", "2M", "-pix_fmt", "nv12", str(stream))
        if not stream.is_file() or not stream.stat().st_size:
            raise RuntimeError("编码器没有输出码流")
        decoded = work / f"encoded-{codec}-decoded.nv12"
        video_command(ffmpeg, "-hwaccel", "none", "-c:v", codec, "-i", str(stream),
                      "-an", "-pix_fmt", "nv12", "-f", "rawvideo", str(decoded))
        return f"码流 {stream.stat().st_size} 字节，软件回解 " + compare_pixels(decoded, expected, max_mae=4.0)

    for codec, title, extension in (("h264", "H.264", "h264"), ("hevc", "H.265", "hevc"), ("av1", "AV1", "ivf")):
        fixture = work / f"sample.{extension}"
        fixture.write_bytes(base64.b64decode(VIDEO_FIXTURES[extension]))
        execute_test(f"VPU {title} 硬件解码", lambda: decode(codec, fixture))
        if codec != "av1":
            execute_test(f"VPU {title} 硬件编码", lambda: encode(codec))


def test_rga(work, ffmpeg):
    check(Path("/dev/rga").is_char_device(), "RGA 设备", "/dev/rga")
    source = work / "rga-input.nv12"
    source.write_bytes(sample_video())
    expected = sample_video(128, 128)

    def resize(core):
        output = work / f"rga-{core}.nv12"
        filters = f"hwupload,scale_rkrga=w=128:h=128:format=nv12:core={core},hwdownload,format=nv12"
        video_command(ffmpeg, "-init_hw_device", "rkmpp=hw", "-filter_hw_device", "hw",
                      "-f", "rawvideo", "-pixel_format", "nv12", "-video_size", f"{WIDTH}x{HEIGHT}",
                      "-framerate", "5", "-i", str(source), "-vf", filters,
                      "-frames:v", str(FRAMES), "-pix_fmt", "nv12", "-f", "rawvideo", str(output))
        return f"{WIDTH}x{HEIGHT} -> 128x128，" + compare_pixels(output, expected, max_mae=2.0)

    for core, title in (("rga3_core0", "RGA3 core0"), ("rga3_core1", "RGA3 core1")):
        execute_test(f"{title} 硬件缩放", lambda: resize(core))

    dma32_heaps = [Path("/dev/dma_heap") / name for name in ("system-dma32", "system-uncached-dma32")]
    if all(heap.is_char_device() for heap in dma32_heaps):
        report("PASS", "RGA2 DMA32 heap", "system-dma32 / system-uncached-dma32")
        execute_test("RGA2 core0 硬件缩放", lambda: resize("rga2_core0"))
    else:
        report("FAIL", "RGA2 DMA32 heap", "缺少 DMA32 heap，需更新 vendor BSP 内核")
        report("SKIP", "RGA2 core0 硬件缩放", "无法保证使用 RGA2 支持的 4 GiB 以下物理内存")


NPU_SOURCE = r'''
#include <rknn_api.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <vector>

struct Context {
    rknn_context value = 0;
    ~Context() { if (value) rknn_destroy(value); }
};

static bool ok(int result, const char *operation) {
    if (result == RKNN_SUCC) return true;
    std::fprintf(stderr, "%s failed: %d\n", operation, result);
    return false;
}

static std::vector<unsigned char> read_file(const char *path) {
    std::ifstream stream(path, std::ios::binary);
    return std::vector<unsigned char>(std::istreambuf_iterator<char>(stream),
                                      std::istreambuf_iterator<char>());
}

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    auto model = read_file(argv[1]);
    auto image = read_file(argv[2]);
    int core = std::atoi(argv[3]);
    if (model.empty() || image.size() != 224 * 224 * 3 || core < 0 || core > 2) return 2;
    Context ctx;
    if (!ok(rknn_init(&ctx.value, model.data(), model.size(), RKNN_FLAG_COLLECT_PERF_MASK, nullptr), "rknn_init")) return 1;
    if (!ok(rknn_set_core_mask(ctx.value, static_cast<rknn_core_mask>(1 << core)), "rknn_set_core_mask")) return 1;
    rknn_sdk_version version{};
    rknn_input_output_num count{};
    rknn_tensor_attr attr{};
    if (!ok(rknn_query(ctx.value, RKNN_QUERY_SDK_VERSION, &version, sizeof(version)), "SDK version") ||
        !ok(rknn_query(ctx.value, RKNN_QUERY_IN_OUT_NUM, &count, sizeof(count)), "input/output count")) return 1;
    if (count.n_input != 1 || count.n_output != 1) return 1;
    if (!ok(rknn_query(ctx.value, RKNN_QUERY_INPUT_ATTR, &attr, sizeof(attr)), "input attributes")) return 1;
    if (attr.n_elems != image.size()) return 1;
    rknn_input input{};
    input.index = 0;
    input.buf = image.data();
    input.size = image.size();
    input.type = RKNN_TENSOR_UINT8;
    input.fmt = RKNN_TENSOR_NHWC;
    if (!ok(rknn_inputs_set(ctx.value, 1, &input), "rknn_inputs_set") ||
        !ok(rknn_run(ctx.value, nullptr), "rknn_run")) return 1;
    rknn_output output{};
    output.index = 0;
    output.want_float = 1;
    if (!ok(rknn_outputs_get(ctx.value, 1, &output, nullptr), "rknn_outputs_get")) return 1;
    auto data = static_cast<float *>(output.buf);
    size_t elements = output.size / sizeof(float);
    int top_class = -1;
    float score = -1.0f;
    if (data && (elements == 1000 || elements == 1001) &&
        std::all_of(data, data + elements, [](float value) { return std::isfinite(value); })) {
        auto best = std::max_element(data, data + elements);
        top_class = best - data;
        score = *best;
    }
    rknn_perf_run perf{};
    bool measured = ok(rknn_query(ctx.value, RKNN_QUERY_PERF_RUN, &perf, sizeof(perf)), "NPU run duration");
    rknn_outputs_release(ctx.value, 1, &output);
    std::printf("core%d, SDK=%s, driver=%s, class=%d, score=%.6f, NPU=%lld us\n",
                core, version.api_version, version.drv_version, top_class, score,
                static_cast<long long>(perf.run_duration));
    return measured && perf.run_duration > 0 && top_class == 156 && score > 0.5f ? 0 : 1;
}
'''


def verify_asset(directory, name, offline):
    relative_url, length, digest = RKNN_ASSETS[name]
    path = directory / name
    if path.is_file():
        data = path.read_bytes()
        if len(data) != length or hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"{path} 校验失败，请换用官方固定版本测试文件")
        return path
    if offline:
        raise SkipTest(f"缺少离线测试文件 {path}")
    print(f"下载官方 RKNN 测试文件 {name}", flush=True)
    try:
        with urllib.request.urlopen(RKNN_DEMO + relative_url, timeout=45) as response:
            data = response.read(length + 1)
    except OSError as error:
        raise SkipTest(f"下载 {name} 失败: {error}；可复制离线测试文件") from error
    if len(data) != length or hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError(f"下载的 {name} SHA-256 校验失败")
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temporary:
        temporary.write(data)
    Path(temporary.name).replace(path)
    return path


def test_npu(work, ffmpeg, assets, offline):
    npu = Path("/sys/bus/platform/devices/fdab0000.npu")
    driver = npu / "driver"
    check(driver.is_symlink(), "RKNPU 驱动绑定", driver.resolve().name if driver.is_symlink() else "未绑定")
    try:
        model = verify_asset(assets, "mobilenet_v1.rknn", offline)
        image = verify_asset(assets, "dog_224x224.jpg", offline)
    except SkipTest as error:
        report("SKIP", "NPU 实际推理", str(error))
        return
    except (OSError, RuntimeError) as error:
        report("FAIL", "NPU 测试数据", str(error))
        return
    compiler = shutil.which("g++")
    if not compiler:
        report("SKIP", "NPU 实际推理", "缺少 g++；请安装 g++ 后再运行 NPU 测试")
        return
    try:
        rgb = work / "dog.rgb"
        video_command(ffmpeg, "-i", str(image), "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", str(rgb))
        if rgb.stat().st_size != 224 * 224 * 3:
            raise RuntimeError("NPU 测试输入尺寸错误")
        source, executable = work / "rknn_test.cpp", work / "rknn_test"
        source.write_text(NPU_SOURCE)
        require_command(compiler, "-std=c++17", "-O2", "-I/usr/local/include", str(source),
                        "-L/usr/local/lib", "-lrknnrt", "-o", str(executable), timeout=90)
    except (OSError, RuntimeError) as error:
        report("FAIL", "NPU 测试准备", str(error))
        return
    for core in range(3):
        execute_test(f"NPU core{core} MobileNet 实际推理", lambda: require_command(str(executable), str(model), str(rgb), str(core), timeout=90))


def test_wifi(scan):
    devices = [device for device in Path("/sys/bus/pci/devices").glob("*")
               if read_text(device / "vendor") == "0x14e4" and read_text(device / "device") == "0x449d"]
    check(bool(devices), "AP6275P PCIe Wi-Fi", ", ".join(device.name for device in devices) or "未发现 14e4:449d")
    drivers = [(device / "driver").resolve().name for device in devices if (device / "driver").is_symlink()]
    check(bool(drivers), "Wi-Fi 驱动绑定", ", ".join(drivers) or "未绑定驱动")
    firmware = Path("/lib/firmware/ap6275p")
    files = ("fw_bcm43752a2_pcie_ag.bin", "clm_bcm43752a2_pcie_ag.blob", "nvram_AP6275P.txt")
    missing = [name for name in files if not (firmware / name).is_file()]
    check(not missing, "AP6275P vendor 固件", ", ".join(missing) if missing else "固件和 NVRAM 齐全")
    if not shutil.which("iw"):
        report("SKIP", "Wi-Fi 接口注册", "缺少 iw")
        return
    code, output = run("iw", "dev")
    interfaces = re.findall(r"(?m)^\s*Interface\s+(\S+)\s*$", output)
    pci_paths = {device.resolve() for device in devices}
    board_interfaces = []
    for interface in interfaces:
        netdev = Path("/sys/class/net") / interface
        parents = ((netdev / "device").resolve(), (netdev / "phy80211/device").resolve())
        if any(parent in pci_paths or pci_paths.intersection(parent.parents) for parent in parents):
            board_interfaces.append(interface)
    # The vendor DHD driver exports its PCI driver as pcieh and netdev as wl.
    if not board_interfaces and "pcieh" in drivers and shutil.which("ethtool"):
        for interface in interfaces:
            info_code, info = run("ethtool", "-i", interface)
            if info_code == 0 and re.search(r"(?im)^driver:\s*(?:wl|dhd|bcmdhd)\s*$", info):
                board_interfaces.append(interface)
    if code == 0 and interfaces and not board_interfaces and drivers:
        report("SKIP", "AP6275P Wi-Fi 接口注册", "无法确认板载 PCIe 设备对应接口。" + output)
    else:
        check(code == 0 and bool(board_interfaces), "AP6275P Wi-Fi 接口注册",
              ", ".join(board_interfaces) or output or "未发现板载无线接口")

    # Permit a scan of the single visible WLAN even when DHD omits the parent link.
    scan_interfaces = board_interfaces or (interfaces if len(interfaces) == 1 and drivers else [])
    for interface in scan_interfaces:
        _, link = run("iw", "dev", interface, "link")
        print(f"Wi-Fi {interface}: {link or '无法读取连接状态'}")
        if not scan:
            continue
        flags = read_text(Path("/sys/class/net") / interface / "flags")
        brought_up = bool(flags) and not (int(flags, 16) & 1)
        if brought_up:
            up_code, up_output = run("ip", "link", "set", "dev", interface, "up")
            if up_code:
                report("FAIL", f"Wi-Fi {interface} 启用", up_output)
                continue
            time.sleep(1)
        try:
            scan_code, result = run("iw", "dev", interface, "scan", timeout=30)
            networks = re.findall(r"(?m)^\s*BSS\s+(\S+)", result)
            if scan_code:
                report("FAIL", f"Wi-Fi {interface} 扫描", result[-1000:])
            elif networks:
                report("PASS", f"Wi-Fi {interface} 扫描", f"发现 {len(networks)} 个 BSS")
            else:
                report("SKIP", f"Wi-Fi {interface} 扫描", "扫描完成，未发现附近接入点")
        finally:
            if brought_up:
                down_code, down_output = run("ip", "link", "set", "dev", interface, "down")
                if down_code:
                    report("FAIL", f"Wi-Fi {interface} 恢复状态", down_output)


def default_assets():
    script = Path(__file__).resolve()
    candidates = (script.parent, script.parent / "jm10-vendor-test-data",
                  script.parent.parent / "output/jm10-vendor-test-data",
                  Path("/usr/local/share/jm10-vendor-test-data"))
    for directory in candidates:
        if all((directory / name).is_file() for name in RKNN_ASSETS):
            return directory
    return script.parent / "jm10-vendor-test-data"


def main():
    parser = argparse.ArgumentParser(description="JM10 vendor 6.1 BSP 硬件加速验证")
    parser.add_argument("--assets-dir", type=Path, default=None, help="RKNN 官方模型及测试图片所在目录")
    parser.add_argument("--offline", action="store_true", help="仅使用本地 RKNN 测试数据")
    parser.add_argument("--scan-wifi", action="store_true", help="额外执行 Wi-Fi 扫描，并恢复原接口启用状态")
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() != 0:
        parser.exit(1, "请在 JM10 上使用 sudo python3 verify-jm10-bsp.py 运行。\n")
    if not os.uname().release.startswith("6.1."):
        parser.exit(1, "该脚本用于 Rockchip vendor 6.1 内核。\n")
    print(f"JM10 vendor BSP 验证，内核 {os.uname().release}")
    with tempfile.TemporaryDirectory(prefix="jm10-bsp-verify-") as directory:
        work = Path(directory)
        test_gpu(work)
        ffmpeg = "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").is_file() else shutil.which("ffmpeg")
        if ffmpeg:
            test_video(work, ffmpeg)
            test_rga(work, ffmpeg)
            test_npu(work, ffmpeg, args.assets_dir or default_assets(), args.offline)
        else:
            report("FAIL", "VPU / RGA / NPU 测试", "缺少 BSP FFmpeg")
        test_wifi(args.scan_wifi)
    print("\n汇总 " + "  ".join(f"{key}={value}" for key, value in RESULTS.items()))
    print("PASS 为当前测试通过，FAIL 为异常，SKIP 为尚未完成验证。")
    return 1 if RESULTS["FAIL"] else 2 if RESULTS["SKIP"] else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--opencl-worker"]:
        try:
            print(opencl_compute(), flush=True)
        except (OSError, RuntimeError, ValueError) as error:
            print(error, file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    sys.exit(main())
