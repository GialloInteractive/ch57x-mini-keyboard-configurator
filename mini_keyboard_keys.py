#!/usr/bin/env python3
r"""Assign keyboard shortcuts to the three keys of a VID_514C/PID_8851 pad.

Examples:

    python .\mini_keyboard_keys.py set 1 ctrl-c
    python .\mini_keyboard_keys.py set 2 ctrl-shift-escape
    python .\mini_keyboard_keys.py set 3 a
    python .\mini_keyboard_keys.py defaults

The default protocol is the CH57x compact/key protocol used by k884x-style
devices. If writes succeed but the key does not change, retry with
`--protocol fd`.
"""

from __future__ import annotations

import argparse
import sys
import time

from mini_keyboard_led import (
    DEFAULT_INTERFACE,
    PID,
    REPORT_ID,
    REPORT_LENGTH,
    VID,
    commit_packet,
    find_keyboard_path,
    kernel32,
    open_device,
    write_report,
)


MacroChord = tuple[int, int | None, list[str]]


MODIFIERS = {
    "ctrl": 0x01,
    "control": 0x01,
    "shift": 0x02,
    "alt": 0x04,
    "opt": 0x04,
    "win": 0x08,
    "cmd": 0x08,
    "meta": 0x08,
    "rctrl": 0x10,
    "rightctrl": 0x10,
    "rshift": 0x20,
    "rightshift": 0x20,
    "ralt": 0x40,
    "rightalt": 0x40,
    "rwin": 0x80,
    "rightwin": 0x80,
}

FD_MODIFIERS = {
    "ctrl": 0xF1,
    "control": 0xF1,
    "shift": 0xF2,
    "alt": 0xF3,
    "opt": 0xF3,
    "win": 0xF4,
    "cmd": 0xF4,
    "meta": 0xF4,
    "rctrl": 0xF5,
    "rightctrl": 0xF5,
    "rshift": 0xF6,
    "rightshift": 0xF6,
    "ralt": 0xF7,
    "rightalt": 0xF7,
    "rwin": 0xF8,
    "rightwin": 0xF8,
}

KEY_CODES = {
    **{chr(ord("a") + i): 0x04 + i for i in range(26)},
    **{str(i): 0x1D + i for i in range(1, 10)},
    "0": 0x27,
    "enter": 0x28,
    "return": 0x28,
    "escape": 0x29,
    "esc": 0x29,
    "backspace": 0x2A,
    "tab": 0x2B,
    "space": 0x2C,
    "minus": 0x2D,
    "-": 0x2D,
    "equal": 0x2E,
    "=": 0x2E,
    "leftbracket": 0x2F,
    "[": 0x2F,
    "rightbracket": 0x30,
    "]": 0x30,
    "backslash": 0x31,
    "\\": 0x31,
    "semicolon": 0x33,
    ";": 0x33,
    "quote": 0x34,
    "'": 0x34,
    "grave": 0x35,
    "backtick": 0x35,
    "`": 0x35,
    "comma": 0x36,
    ",": 0x36,
    "dot": 0x37,
    "period": 0x37,
    ".": 0x37,
    "slash": 0x38,
    "/": 0x38,
    "capslock": 0x39,
    "printscreen": 0x46,
    "scrolllock": 0x47,
    "pause": 0x48,
    "insert": 0x49,
    "ins": 0x49,
    "home": 0x4A,
    "pageup": 0x4B,
    "pgup": 0x4B,
    "delete": 0x4C,
    "del": 0x4C,
    "end": 0x4D,
    "pagedown": 0x4E,
    "pgdn": 0x4E,
    "right": 0x4F,
    "left": 0x50,
    "down": 0x51,
    "up": 0x52,
    "numlock": 0x53,
    "numpadslash": 0x54,
    "numpadasterisk": 0x55,
    "numpadminus": 0x56,
    "numpadplus": 0x57,
    "numpadenter": 0x58,
    "numpad1": 0x59,
    "numpad2": 0x5A,
    "numpad3": 0x5B,
    "numpad4": 0x5C,
    "numpad5": 0x5D,
    "numpad6": 0x5E,
    "numpad7": 0x5F,
    "numpad8": 0x60,
    "numpad9": 0x61,
    "numpad0": 0x62,
    "numpaddot": 0x63,
    "application": 0x65,
}

for number in range(1, 25):
    KEY_CODES[f"f{number}"] = 0x3A + number - 1

DEFAULT_ASSIGNMENTS = [(1, "ctrl-c"), (2, "ctrl-v"), (3, "ctrl-x")]


def normalize_combo(text: str) -> list[str]:
    return [part.strip().lower() for part in text.replace("+", "-").split("-") if part.strip()]


def parse_key_code(name: str) -> int:
    text = name.strip().lower()
    if text.startswith("<") and text.endswith(">"):
        text = text[1:-1]
    if text.startswith("0x"):
        value = int(text, 16)
    elif text.isdigit():
        value = int(text, 10)
    else:
        if text not in KEY_CODES:
            raise ValueError(f"Unknown key '{name}'. Try a, f5, enter, escape, delete, up, etc.")
        value = KEY_CODES[text]
    if not 0 <= value <= 0xFF:
        raise ValueError("Custom HID key code must fit in one byte.")
    return value


def parse_chord(text: str) -> MacroChord:
    """Parse one key chord, such as ctrl-shift-s or alt-tab."""
    modifiers = 0
    modifier_names: list[str] = []
    key_code: int | None = None
    for part in normalize_combo(text):
        if part in MODIFIERS:
            modifiers |= MODIFIERS[part]
            modifier_names.append(part)
        else:
            if key_code is not None:
                raise ValueError(f"Only one non-modifier key is allowed in '{text}'.")
            key_code = parse_key_code(part)
    return modifiers, key_code, modifier_names


def parse_macro(text: str) -> list[MacroChord]:
    """Parse a comma-separated sequence of chords into HID key data."""
    chords = [part.strip() for part in text.split(",") if part.strip()]
    if not chords:
        raise ValueError("Empty macro.")
    if len(chords) > 18:
        raise ValueError("A macro can contain at most 18 chords.")
    return [parse_chord(chord) for chord in chords]


def aa_packet() -> bytes:
    packet = bytearray(REPORT_LENGTH)
    packet[0] = REPORT_ID
    packet[1] = 0xAA
    packet[2] = 0xAA
    return bytes(packet)


def fe_key_packet(key_id: int, layer: int, macro: list[MacroChord]) -> bytes:
    """Build the compact key packet confirmed on the tested keyboard."""
    packet = bytearray(REPORT_LENGTH)
    packet[0] = REPORT_ID
    packet[1] = 0xFE
    packet[2] = key_id
    packet[3] = layer
    packet[4] = 0x01
    # The compact protocol stores modifier-only shortcuts with a zero count.
    packet[10] = 0 if len(macro) == 1 and macro[0][1] is None else len(macro)
    index = 11
    for modifiers, key_code, _modifier_names in macro:
        packet[index] = modifiers
        packet[index + 1] = 0 if key_code is None else key_code
        index += 2
    return bytes(packet)


def fd_modifier_code(name: str) -> int:
    if name not in FD_MODIFIERS:
        raise ValueError(f"Modifier '{name}' is not supported by fd protocol.")
    return FD_MODIFIERS[name]


def validate_key_target(key_id: int, layer: int) -> None:
    if key_id not in {1, 2, 3}:
        raise ValueError("Key id must be 1, 2, or 3.")
    if layer not in {1, 2, 3}:
        raise ValueError("Layer must be 1, 2, or 3.")


def fd_key_packet(key_id: int, layer: int, macro: list[MacroChord]) -> bytes:
    """Build the alternate key packet used by some related CH57x devices."""
    sequence: list[int] = []
    for _modifiers, key_code, modifier_names in macro:
        for name in modifier_names:
            sequence.extend([0, 0, fd_modifier_code(name)])
        if key_code is not None:
            sequence.extend([0, 0, key_code])
    if len(sequence) // 3 > 18:
        raise ValueError("fd protocol can contain at most 18 key/modifier entries.")

    packet = bytearray(REPORT_LENGTH)
    packet[0] = REPORT_ID
    packet[1] = 0xFD
    packet[2] = key_id
    packet[3] = layer
    packet[4] = 0x01
    packet[5] = 0
    packet[6] = len(sequence) // 3
    packet[7 : 7 + len(sequence)] = bytes(sequence)
    return bytes(packet)


def packets_for_assignment(protocol: str, key_id: int, layer: int, macro_text: str) -> list[bytes]:
    validate_key_target(key_id, layer)
    macro = parse_macro(macro_text)
    if protocol == "fe":
        return [fe_key_packet(key_id, layer, macro), aa_packet(), commit_packet(), aa_packet()]
    if protocol == "fd":
        return [fd_key_packet(key_id, layer, macro), commit_packet()]
    raise ValueError(f"Unknown key protocol '{protocol}'.")


def apply_packets(path: str, packets: list[bytes], timeout_ms: int, delay_ms: int, dry_run: bool) -> None:
    print(f"HID path: {path}")
    for packet in packets:
        print("packet:", packet[:24].hex(" "), "...")
    if dry_run:
        return

    handle = open_device(path)
    try:
        for packet in packets:
            written = write_report(handle, packet, timeout_ms)
            print(f"wrote {written} bytes")
            if delay_ms > 0:
                time.sleep(delay_ms / 1000)
    finally:
        kernel32.CloseHandle(handle)


def assignment_pairs(args: argparse.Namespace) -> list[tuple[int, str]]:
    if args.command == "defaults":
        return DEFAULT_ASSIGNMENTS
    return [(args.key, args.macro)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Assign keyboard shortcuts to keys 1-3 on the mini keyboard."
    )
    parser.add_argument("--vid", type=lambda s: int(s, 0), default=VID)
    parser.add_argument("--pid", type=lambda s: int(s, 0), default=PID)
    parser.add_argument("--interface", default=DEFAULT_INTERFACE)
    parser.add_argument("--path", help="Explicit HID path, bypassing auto-detection.")
    parser.add_argument("--layer", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--protocol", choices=["fe", "fd"], default="fe")
    parser.add_argument("--delay-ms", type=int, default=150)
    parser.add_argument("--timeout-ms", type=int, default=1000)
    parser.add_argument("--dry-run", action="store_true", default=False)

    subparsers = parser.add_subparsers(dest="command", required=True)

    set_parser = subparsers.add_parser("set", help="Assign one key.")
    set_parser.add_argument("key", type=int, choices=[1, 2, 3])
    set_parser.add_argument("macro", help="Example: ctrl-c, ctrl-shift-escape, a, f5.")
    set_parser.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)

    defaults_parser = subparsers.add_parser("defaults", help="Restore key 1=copy, key 2=paste, key 3=cut.")
    defaults_parser.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)
    return parser


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    path = args.path or find_keyboard_path(args.vid, args.pid, args.interface)

    packets: list[bytes] = []
    for key_id, macro_text in assignment_pairs(args):
        packets.extend(packets_for_assignment(args.protocol, key_id, args.layer, macro_text))

    apply_packets(path, packets, args.timeout_ms, args.delay_ms, args.dry_run)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
