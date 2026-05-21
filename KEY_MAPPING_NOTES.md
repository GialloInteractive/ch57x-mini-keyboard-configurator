# Mini Keyboard Key Mapping Notes

`mini_keyboard_keys.py` writes keyboard shortcuts to the three physical keys.

## Basic Examples

```powershell
python .\mini_keyboard_keys.py set 1 ctrl-z
python .\mini_keyboard_keys.py set 2 ctrl-shift-escape
python .\mini_keyboard_keys.py set 3 a
python .\mini_keyboard_keys.py set 1 f5
python .\mini_keyboard_keys.py set 1 ctrl-c,ctrl-v
```

The last example is a short macro sequence: first `Ctrl+C`, then `Ctrl+V`.

## Restore Defaults

The tested keyboard shipped with this default layout:

- key 1: `ctrl-c`
- key 2: `ctrl-v`
- key 3: `ctrl-x`

Restore it with:

```powershell
python .\mini_keyboard_keys.py defaults
```

## Target Layers

Use `--layer` to choose which stored layer receives the assignment:

```powershell
python .\mini_keyboard_keys.py --layer 1 set 1 ctrl-c
python .\mini_keyboard_keys.py --layer 2 set 1 ctrl-z
python .\mini_keyboard_keys.py --layer 3 set 1 f5
```

This selects the layer to write. A physical or firmware-level layer switch has
not been confirmed on the tested 3-key keyboard, so layer 1 is the safest
default for normal use.

## Dry Run

Use `--dry-run` to print the packets without writing to the keyboard:

```powershell
python .\mini_keyboard_keys.py set 1 ctrl-z --dry-run
python .\mini_keyboard_keys.py defaults --dry-run
```

## Protocol Choice

The default key protocol is `fe`, matching the compact CH57x key-mapping
protocol confirmed on the tested `VID_514C / PID_8851` keyboard:

```text
03 FE <key> <layer> 01 00 00 00 00 00 <count> <modifiers> <hid-key> ...
03 AA AA ...
03 FD FE FF ...
03 AA AA ...
```

If a write succeeds but the physical key does not change, retry with:

```powershell
python .\mini_keyboard_keys.py --protocol fd set 1 ctrl-z
```

`fd` is an alternate protocol seen on some related 8850/8851-style devices. It
is included for experiments, but `fe` is the confirmed path for the tested
keyboard.

## Supported Shortcut Syntax

Use `-` or `+` between keys:

```text
ctrl-c
ctrl+shift+s
alt-tab
win-r
ctrl-alt-delete
```

Use commas for sequences:

```text
ctrl-c,ctrl-v
```

Common keys include letters, digits, `f1`..`f24`, `enter`, `escape`, `tab`,
`space`, `backspace`, `delete`, `insert`, `home`, `end`, `pageup`, `pagedown`,
`up`, `down`, `left`, and `right`.
