# Mini Keyboard LED Notes

## What changed

During reverse engineering, the vendor configurator bundled with the tested
keyboard appeared to be an older .NET/WinForms tool built for a different CH57x
keyboard family. That vendor binary is intentionally not included in this
repository.

The older tool expected:

- USB vendor id `0x1189`
- LED command style `03 A1 ...`, `03 B0 ...`, `03 AA ...`
- HID interface filter `mi_01`

This keyboard presents itself as:

- vendor id: `0x514C`
- product id: `0x8851`
- vendor HID interface: `mi_00`
- HID output report length: 65 bytes
- report id: `0x03`

Changing only the device identifiers was enough for that old tool to detect the
keyboard, but not enough to configure it. Windows accepted the HID writes, while
the keyboard ignored them because the command format was still wrong for this
device.

## Compact LED command that worked

The packet that appears to match this device is the compact CH57x LED command:

```text
03 FE B0 LL 08 00 00 00 00 00 01 00 CC 00 ...
03 FD FE FF 00 ...
```

Where:

- `LL` is the visible layer number: `01`, `02`, `03`.
- `CC` is the compact LED code.
- `51` means steady cyan: color `5`, mode `1`.
- `11` means steady red: color `1`, mode `1`.
- `00` means off.

`mini_keyboard_led.py` now uses this compact protocol by default.

## RGB table command

The newer SIKAI software uses an RGB packet shaped like this:

```text
03 FE B0 LL MM RR GG BB RR GG BB ... 00
```

Where:

- `03` is the HID report id.
- `FE B0` is the RGB programming command.
- `LL` is the zero-based layer index: `00`, `01`, `02`.
- `MM` is the LED mode.
- The next 48 bytes are 16 RGB triples, one per key/LED slot.

The final programming packet found in the newer software is:

```text
03 FD FE FF 00 ...
```

This command exists in the newer software, but on this keyboard it may write
successfully without changing the visible LED state. It is available with
`--protocol rgb-table` for experiments.

## Known LED modes

These are the compact CH57x mode codes used by this keyboard family:

- `0`: off
- `1`: backlight / steady
- `2`: shock
- `3`: shock2
- `4`: press
- `5`: white backlight

Earlier versions of this project called modes `2` and `3` `glow-forward` and
`glow-backward`, following names seen in newer SIKAI software. On this compact
protocol they are better treated as reactive effects rather than continuous
glow effects: the LEDs may stay off until a key is pressed.

## Example commands

```powershell
python .\mini_keyboard_led.py steady cyan
python .\mini_keyboard_led.py shock cyan
python .\mini_keyboard_led.py shock2 cyan
python .\mini_keyboard_led.py press cyan
python .\mini_keyboard_led.py steady "#ff0000"
python .\mini_keyboard_led.py off
python .\mini_keyboard_led.py steady off
python .\mini_keyboard_led.py steady white --layer 1
python .\mini_keyboard_led.py steady white --all-layers
python .\mini_keyboard_led.py steady cyan --protocol rgb-table --layer 1 --no-commit
```

If a write times out or the keyboard stops accepting commands, unplugging and
replugging the USB cable resets the HID state. This can happen while
reverse-engineering because the device may light the LEDs from the first packet
but then stop completing later USB writes.
