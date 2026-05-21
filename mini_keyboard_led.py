#!/usr/bin/env python3
"""LED control and low-level HID helpers for VID_514C/PID_8851 keyboards.

The confirmed path for this device is the compact CH57x LED command:

    03 FE B0 <visible_layer> 08 00 00 00 00 00 01 00 <compact_code> ...

An experimental RGB-table packet is also kept for comparison with newer SIKAI
software, but the compact protocol is the default because it was verified on
the tested keyboard.
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
from ctypes import wintypes


VID = 0x514C
PID = 0x8851
DEFAULT_INTERFACE = "mi_00"
REPORT_ID = 0x03
REPORT_LENGTH = 65

MODE_NAMES = {
    "off": 0,
    "backlight": 1,
    "steady": 1,
    "shock": 2,
    "shock2": 3,
    "glow-forward": 2,
    "glow-backward": 3,
    "press": 4,
    "white": 5,
}

COMPACT_COLOR_INDEX = {
    "white": 0,
    "red": 1,
    "orange": 2,
    "yellow": 3,
    "green": 4,
    "cyan": 5,
    "blue": 6,
    "purple": 7,
}

COLORS = {
    "off": (0, 0, 0),
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "orange": (255, 128, 60),
    "yellow": (255, 255, 60),
    "green": (0, 255, 0),
    "cyan": (0, 255, 255),
    "blue": (0, 0, 255),
    "purple": (128, 0, 128),
    "pink": (255, 0, 255),
}


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
hid = ctypes.WinDLL("hid", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 0x102
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("ClassGuid", GUID),
        ("DevInst", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]


hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetHidGuid.restype = None

setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID),
    wintypes.LPCWSTR,
    wintypes.HWND,
    wintypes.DWORD,
]
setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE

setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(SP_DEVINFO_DATA),
    ctypes.POINTER(GUID),
    wintypes.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL

setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(SP_DEVINFO_DATA),
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL

setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.LPVOID,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
kernel32.CreateFileW.restype = wintypes.HANDLE

kernel32.WriteFile.argtypes = [
    wintypes.HANDLE,
    wintypes.LPCVOID,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(OVERLAPPED),
]
kernel32.WriteFile.restype = wintypes.BOOL

kernel32.CreateEventW.argtypes = [
    wintypes.LPVOID,
    wintypes.BOOL,
    wintypes.BOOL,
    wintypes.LPCWSTR,
]
kernel32.CreateEventW.restype = wintypes.HANDLE

kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD

kernel32.GetOverlappedResult.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(OVERLAPPED),
    ctypes.POINTER(wintypes.DWORD),
    wintypes.BOOL,
]
kernel32.GetOverlappedResult.restype = wintypes.BOOL

kernel32.CancelIo.argtypes = [wintypes.HANDLE]
kernel32.CancelIo.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


def win_error() -> int:
    return ctypes.get_last_error()


def hid_guid() -> GUID:
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    return guid


def enumerate_hid_paths() -> list[str]:
    guid = hid_guid()
    info_set = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if info_set == INVALID_HANDLE_VALUE:
        raise OSError(win_error(), "SetupDiGetClassDevsW failed")

    paths: list[str] = []
    try:
        index = 0
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            ok = setupapi.SetupDiEnumDeviceInterfaces(
                info_set, None, ctypes.byref(guid), index, ctypes.byref(iface)
            )
            if not ok:
                break

            needed = wintypes.DWORD(0)
            devinfo = SP_DEVINFO_DATA()
            devinfo.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                info_set, ctypes.byref(iface), None, 0, ctypes.byref(needed), ctypes.byref(devinfo)
            )
            buf = ctypes.create_string_buffer(needed.value)
            ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0] = (
                8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            )
            ok = setupapi.SetupDiGetDeviceInterfaceDetailW(
                info_set,
                ctypes.byref(iface),
                buf,
                needed,
                None,
                ctypes.byref(devinfo),
            )
            if ok:
                path_offset = ctypes.sizeof(wintypes.DWORD)
                path = ctypes.wstring_at(ctypes.addressof(buf) + path_offset)
                paths.append(path)
            index += 1
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info_set)
    return paths


def find_keyboard_path(vid: int, pid: int, interface: str) -> str:
    """Return the vendor HID path for the requested USB interface."""
    needle = f"vid_{vid:04x}&pid_{pid:04x}&{interface.lower()}"
    matches = [p for p in enumerate_hid_paths() if needle in p.lower()]
    if not matches:
        raise RuntimeError(f"No HID path found for {needle}")
    return matches[0]


def open_device(path: str) -> wintypes.HANDLE:
    handle = kernel32.CreateFileW(
        path,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        FILE_FLAG_OVERLAPPED,
        None,
    )
    if handle == INVALID_HANDLE_VALUE:
        raise OSError(win_error(), f"CreateFileW failed for {path}")
    return handle


def write_report(handle: wintypes.HANDLE, packet: bytes, timeout_ms: int) -> int:
    """Write one 65-byte HID output report and wait for completion."""
    if len(packet) != REPORT_LENGTH:
        raise ValueError(f"HID packet must be {REPORT_LENGTH} bytes, got {len(packet)}")

    buf = (ctypes.c_ubyte * len(packet)).from_buffer_copy(packet)
    event = kernel32.CreateEventW(None, True, False, None)
    if not event:
        raise OSError(win_error(), "CreateEventW failed")

    try:
        overlapped = OVERLAPPED()
        overlapped.hEvent = event
        written = wintypes.DWORD(0)
        ok = kernel32.WriteFile(
            handle,
            buf,
            len(packet),
            ctypes.byref(written),
            ctypes.byref(overlapped),
        )
        err = win_error()
        if not ok and err == ERROR_IO_PENDING:
            wait = kernel32.WaitForSingleObject(event, timeout_ms)
            if wait == WAIT_OBJECT_0:
                ok = kernel32.GetOverlappedResult(
                    handle, ctypes.byref(overlapped), ctypes.byref(written), False
                )
                err = win_error()
            elif wait == WAIT_TIMEOUT:
                kernel32.CancelIo(handle)
                raise TimeoutError(
                    "HID write timed out. Unplug and replug the keyboard, then retry a single-layer command."
                )
            else:
                kernel32.CancelIo(handle)
                raise OSError(wait, "WaitForSingleObject failed")
        if not ok:
            raise OSError(err, "WriteFile failed")
        return written.value
    finally:
        kernel32.CloseHandle(event)


def parse_color(value: str) -> tuple[int, int, int]:
    text = value.strip().lower()
    if text in COLORS:
        return COLORS[text]
    if text.startswith("#"):
        text = text[1:]
    if len(text) == 6:
        try:
            red = int(text[0:2], 16)
            green = int(text[2:4], 16)
            blue = int(text[4:6], 16)
            return red, green, blue
        except ValueError:
            pass
    raise argparse.ArgumentTypeError(
        f"Unknown color '{value}'. Use one of {', '.join(COLORS)} or #RRGGBB."
    )


def mode_value(value: str) -> int:
    text = value.strip().lower()
    if text in MODE_NAMES:
        return MODE_NAMES[text]
    try:
        mode = int(text, 0)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Unknown mode '{value}'. Use one of {', '.join(MODE_NAMES)} or 0..5."
        ) from None
    if not 0 <= mode <= 5:
        raise argparse.ArgumentTypeError("Mode must be in range 0..5.")
    return mode


def rgb_packet(layer_zero_based: int, mode: int, color: tuple[int, int, int]) -> bytes:
    if not 0 <= layer_zero_based <= 2:
        raise ValueError("RGB table layer must be 0, 1, or 2.")
    if not 0 <= mode <= 5:
        raise ValueError("LED mode must be in range 0..5.")

    packet = bytearray(REPORT_LENGTH)
    packet[0] = REPORT_ID
    packet[1] = 0xFE
    packet[2] = 0xB0
    packet[3] = layer_zero_based
    packet[4] = mode
    if mode == 0:
        color = (0, 0, 0)
    r, g, b = color
    packet[5 : 5 + 48] = bytes([r, g, b] * 16)
    return bytes(packet)


def compact_led_code(mode: int, color_name: str) -> int:
    color_name = color_name.strip().lower()
    if not 0 <= mode <= 5:
        raise ValueError("LED mode must be in range 0..5.")
    if mode == 0 or color_name in {"off", "black"}:
        return 0x00
    if mode == 5 or color_name == "white":
        return 0x05
    if color_name not in COMPACT_COLOR_INDEX:
        raise ValueError(
            "Compact protocol supports only: "
            + ", ".join(["off", "black", *COMPACT_COLOR_INDEX])
        )
    return (COMPACT_COLOR_INDEX[color_name] << 4) | mode


def compact_packet(layer_visible: int, mode: int, color_name: str) -> bytes:
    if layer_visible not in {1, 2, 3}:
        raise ValueError("Visible layer must be 1, 2, or 3.")

    packet = bytearray(REPORT_LENGTH)
    packet[0] = REPORT_ID
    packet[1] = 0xFE
    packet[2] = 0xB0
    packet[3] = layer_visible
    packet[4] = 0x08
    packet[10] = 0x01
    packet[11] = 0x00
    packet[12] = compact_led_code(mode, color_name)
    return bytes(packet)


def commit_packet() -> bytes:
    packet = bytearray(REPORT_LENGTH)
    packet[0] = REPORT_ID
    packet[1] = 0xFD
    packet[2] = 0xFE
    packet[3] = 0xFF
    return bytes(packet)


def visible_layers(args: argparse.Namespace) -> list[int]:
    if args.all_layers:
        return [1, 2, 3]
    return args.layer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Set RGB LEDs on a VID_514C/PID_8851 mini keyboard."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="steady",
        type=mode_value,
        help="LED mode: off, backlight/steady, shock, shock2, press, white, or 0..5.",
    )
    parser.add_argument(
        "color",
        nargs="?",
        default="white",
        type=str,
        help="Color name or #RRGGBB. Ignored by some modes.",
    )
    parser.add_argument(
        "--protocol",
        choices=["compact", "rgb-table"],
        default="compact",
        help="compact is the safer CH57x LED command; rgb-table is the newer 48-byte RGB table.",
    )
    parser.add_argument(
        "--layer",
        action="append",
        type=int,
        choices=[1, 2, 3],
        default=None,
        help="Visible layer number to update. Can be repeated. Default: 1.",
    )
    parser.add_argument(
        "--all-layers",
        action="store_true",
        help="Update visible layers 1, 2, and 3.",
    )
    parser.add_argument("--vid", type=lambda s: int(s, 0), default=VID)
    parser.add_argument("--pid", type=lambda s: int(s, 0), default=PID)
    parser.add_argument("--interface", default=DEFAULT_INTERFACE)
    parser.add_argument("--path", help="Explicit HID path, bypassing auto-detection.")
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Send 03 FD FE FF after rgb-table packets. Compact protocol commits by default.",
    )
    parser.add_argument(
        "--no-commit",
        action="store_true",
        help="Do not send the final 03 FD FE FF packet.",
    )
    parser.add_argument("--delay-ms", type=int, default=150)
    parser.add_argument("--timeout-ms", type=int, default=1000)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.layer is None:
        args.layer = [1]

    path = args.path or find_keyboard_path(args.vid, args.pid, args.interface)
    layers = visible_layers(args)

    if args.protocol == "compact":
        color_name = args.color.strip().lower()
        if color_name.startswith("#"):
            parsed = parse_color(color_name)
            color_name = next((name for name, rgb in COLORS.items() if rgb == parsed), "")
        packets = [compact_packet(layer, args.mode, color_name) for layer in layers]
        should_commit = not args.no_commit
    else:
        color = parse_color(args.color)
        packets = [rgb_packet(layer - 1, args.mode, color) for layer in layers]
        should_commit = args.commit and not args.no_commit

    if should_commit:
        packets.append(commit_packet())

    print(f"HID path: {path}")
    for packet in packets:
        print("packet:", packet[:16].hex(" "), "...")

    if args.dry_run:
        return 0

    handle = open_device(path)
    try:
        for packet in packets:
            written = write_report(handle, packet, args.timeout_ms)
            print(f"wrote {written} bytes")
            if args.delay_ms > 0:
                time.sleep(args.delay_ms / 1000)
    finally:
        kernel32.CloseHandle(handle)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
