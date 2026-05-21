# Mini Keyboard Configurator

Windows tools for configuring a `VID_514C / PID_8851` CH57x-style mini USB
keyboard.

This project started as a reverse-engineering effort for a small 3-key macro
keyboard whose vendor software did not detect the device at all. After adjusting
the expected USB identifiers and HID interface, detection worked, but key and
LED configuration still had no effect because the keyboard used a different
command protocol. The working protocol is now wrapped in command-line tools and
a simple graphical interface.

## Reference Product

The tested device is sold as a small programmable 3-key USB macro keyboard for
cut/copy/paste shortcuts, with mechanical hot-swap switches and LED lighting:
[SinLoon Mini 3-Key Cut Copy Paste Keyboard](https://amzn.eu/d/0aszkjj6)
(ASIN `B0D1K22NGQ`).

## Features

- Detects the vendor HID interface `MI_00`.
- Configures the three physical keys.
- Supports common keyboard shortcuts such as `ctrl-c`, `ctrl-v`, `ctrl-z`,
  `alt-tab`, `win-r`, and `ctrl-shift-escape`.
- Supports short macro sequences such as `ctrl-c,ctrl-v`.
- Configures LED modes and colors. Confirmed modes include backlight, off, and
  reactive shock/press effects.
- Includes a Tkinter GUI, so no third-party Python packages are required.

## Quick Start

Use Python 3.10 or newer on Windows.

```powershell
python .\mini_keyboard_gui.py
```

Or double-click:

```text
run_gui.bat
```

The GUI has three tabs:

- `Keys`: assign shortcuts to key 1, key 2, and key 3.
- `LEDs`: choose LED mode, color, and target layer.
- `Settings`: adjust timeout and write delay.

Layer selectors choose which device layer is written. Runtime layer switching is
device-specific and has not been confirmed on the tested 3-key unit.

## Command-Line Examples

Set key mappings:

```powershell
python .\mini_keyboard_keys.py set 1 ctrl-z
python .\mini_keyboard_keys.py set 2 ctrl-shift-escape
python .\mini_keyboard_keys.py set 3 a
```

Restore the factory mapping discovered during testing:

```powershell
python .\mini_keyboard_keys.py defaults
```

Set LEDs:

```powershell
python .\mini_keyboard_led.py steady cyan
python .\mini_keyboard_led.py shock cyan
python .\mini_keyboard_led.py press cyan
python .\mini_keyboard_led.py steady red
python .\mini_keyboard_led.py off
```

## Supported Device

The confirmed device exposes:

- vendor id: `0x514C`
- product id: `0x8851`
- vendor HID interface: `mi_00`
- HID report id: `0x03`
- HID output report length: 65 bytes

Other CH57x mini keyboards may use related protocols, but they are not yet
confirmed.

## Technical Notes

- LED protocol details: [LED_PROTOCOL_NOTES.md](LED_PROTOCOL_NOTES.md)
- Key mapping protocol details: [KEY_MAPPING_NOTES.md](KEY_MAPPING_NOTES.md)

## Safety Notes

While experimenting, a malformed or unsupported packet may make the keyboard
stop accepting HID writes until it is unplugged and replugged. The default GUI
and CLI paths use only the packets confirmed on the tested keyboard.

The original vendor binaries are not part of this project and should not be
committed to the public repository.
