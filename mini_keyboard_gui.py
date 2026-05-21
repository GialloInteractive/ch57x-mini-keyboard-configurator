#!/usr/bin/env python3
"""Graphical configurator for the VID_514C/PID_8851 mini keyboard."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

import mini_keyboard_keys as key_api
import mini_keyboard_led as led_api


APP_TITLE = "Mini Keyboard Configurator"
DEFAULT_TIMEOUT_MS = 1000
DEFAULT_DELAY_MS = 150
AsyncWork = Callable[[], object]

LED_MODES = {
    "Off": "off",
    "Backlight": "steady",
    "Shock": "shock",
    "Shock 2": "shock2",
    "Press": "press",
    "White backlight": "white",
}

LED_COLORS = [
    ("White", "white", "#f4f4f4"),
    ("Red", "red", "#d83b3b"),
    ("Orange", "orange", "#e9823a"),
    ("Yellow", "yellow", "#e3c642"),
    ("Green", "green", "#3f9f59"),
    ("Cyan", "cyan", "#24a8b8"),
    ("Blue", "blue", "#3d6fd1"),
    ("Purple", "purple", "#8557c8"),
]

COMMON_MACROS = [
    "ctrl-c",
    "ctrl-v",
    "ctrl-x",
    "ctrl-z",
    "ctrl-y",
    "ctrl-a",
    "ctrl-s",
    "ctrl-shift-s",
    "alt-tab",
    "win-r",
    "ctrl-shift-escape",
    "enter",
    "escape",
    "f5",
]


class App(ttk.Frame):
    def __init__(self, root: tk.Tk) -> None:
        super().__init__(root, padding=16)
        self.root = root
        # Worker threads send results here; Tk widgets are updated only in the main thread.
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.device_path: str | None = None
        self.status_var = tk.StringVar(value="Device not checked")
        self.path_var = tk.StringVar(value="")
        self.timeout_var = tk.IntVar(value=DEFAULT_TIMEOUT_MS)
        self.delay_var = tk.IntVar(value=DEFAULT_DELAY_MS)

        self.key_layer_var = tk.IntVar(value=1)
        self.key_protocol_var = tk.StringVar(value="fe")
        self.key_vars = [
            tk.StringVar(value=value)
            for value in ("ctrl-c", "ctrl-v", "ctrl-x")
        ]

        self.led_layer_vars = [tk.BooleanVar(value=i == 0) for i in range(3)]
        self.led_mode_var = tk.StringVar(value="Backlight")
        self.led_color_var = tk.StringVar(value="cyan")
        self.led_protocol_var = tk.StringVar(value="compact")
        self.led_commit_var = tk.BooleanVar(value=True)

        self._configure_style()
        self._build()
        self.after(100, self._poll_events)
        self.after(200, self.detect_device)

    def _configure_style(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f7f8fa")
        style.configure("Panel.TFrame", background="#ffffff", relief="solid", borderwidth=1)
        style.configure("TLabel", background="#f7f8fa", foreground="#1e242c", font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background="#ffffff", foreground="#1e242c", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#f7f8fa", foreground="#1c2733", font=("Segoe UI", 18, "bold"))
        style.configure("Subtitle.TLabel", background="#f7f8fa", foreground="#667180", font=("Segoe UI", 10))
        style.configure("Status.TLabel", background="#eef2f7", foreground="#1e242c", padding=(10, 7))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("TNotebook", background="#f7f8fa", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 8), font=("Segoe UI", 10))

    def _build(self) -> None:
        self.root.title(APP_TITLE)
        self.root.geometry("820x620")
        self.root.minsize(760, 560)
        self.grid(sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self._build_header()
        self._build_device_panel()

        notebook = ttk.Notebook(self)
        notebook.grid(row=2, column=0, sticky="nsew", pady=(14, 0))

        keys_tab = ttk.Frame(notebook, padding=14)
        leds_tab = ttk.Frame(notebook, padding=14)
        settings_tab = ttk.Frame(notebook, padding=14)
        notebook.add(keys_tab, text="Keys")
        notebook.add(leds_tab, text="LEDs")
        notebook.add(settings_tab, text="Settings")

        self._build_keys_tab(keys_tab)
        self._build_leds_tab(leds_tab)
        self._build_settings_tab(settings_tab)
        self._build_log()

    def _build_header(self) -> None:
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Configure key shortcuts and LED modes for the VID_514C / PID_8851 mini keyboard.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    def _build_device_panel(self) -> None:
        panel = ttk.Frame(self, style="Panel.TFrame", padding=12)
        panel.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="Device", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.status_var, style="Panel.TLabel").grid(
            row=0, column=1, sticky="w", padx=(12, 0)
        )
        ttk.Button(panel, text="Detect", command=self.detect_device).grid(row=0, column=2, sticky="e")
        ttk.Label(panel, textvariable=self.path_var, style="Panel.TLabel").grid(
            row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0)
        )

    def _build_keys_tab(self, tab: ttk.Frame) -> None:
        tab.columnconfigure(0, weight=1)

        controls = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        controls.grid(row=0, column=0, sticky="ew")
        ttk.Label(controls, text="Target layer", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(controls, from_=1, to=3, textvariable=self.key_layer_var, width=6).grid(
            row=0, column=1, sticky="w", padx=(8, 22)
        )
        ttk.Label(controls, text="Protocol", style="Panel.TLabel").grid(row=0, column=2, sticky="w")
        ttk.Combobox(controls, textvariable=self.key_protocol_var, values=["fe", "fd"], width=8, state="readonly").grid(
            row=0, column=3, sticky="w", padx=(8, 22)
        )
        ttk.Button(controls, text="Restore Copy/Paste/Cut", command=self.restore_default_keys).grid(
            row=0, column=4, sticky="e"
        )
        controls.columnconfigure(5, weight=1)

        grid = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        grid.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        grid.columnconfigure(1, weight=1)
        for index, var in enumerate(self.key_vars, start=1):
            row = index - 1
            ttk.Label(grid, text=f"Key {index}", style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=7)
            combo = ttk.Combobox(grid, textvariable=var, values=COMMON_MACROS)
            combo.grid(row=row, column=1, sticky="ew", padx=(12, 8), pady=7)
            ttk.Button(grid, text="Apply", command=lambda key=index: self.apply_key(key)).grid(
                row=row, column=2, pady=7
            )
        ttk.Button(grid, text="Apply All", style="Accent.TButton", command=self.apply_all_keys).grid(
            row=3, column=2, sticky="e", pady=(10, 0)
        )

    def _build_leds_tab(self, tab: ttk.Frame) -> None:
        tab.columnconfigure(0, weight=1)
        panel = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        panel.grid(row=0, column=0, sticky="ew")
        panel.columnconfigure(1, weight=1)

        ttk.Label(panel, text="Target layers", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        layer_box = ttk.Frame(panel, style="Panel.TFrame")
        layer_box.grid(row=0, column=1, sticky="w", padx=(12, 0))
        for index, var in enumerate(self.led_layer_vars, start=1):
            ttk.Checkbutton(layer_box, text=str(index), variable=var).grid(row=0, column=index - 1, padx=(0, 10))

        ttk.Label(panel, text="Mode", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=(12, 0))
        ttk.Combobox(panel, textvariable=self.led_mode_var, values=list(LED_MODES), width=18, state="readonly").grid(
            row=1, column=1, sticky="w", padx=(12, 0), pady=(12, 0)
        )

        ttk.Label(panel, text="Color", style="Panel.TLabel").grid(row=2, column=0, sticky="nw", pady=(12, 0))
        palette = ttk.Frame(panel, style="Panel.TFrame")
        palette.grid(row=2, column=1, sticky="w", padx=(12, 0), pady=(12, 0))
        for index, (label, value, color) in enumerate(LED_COLORS):
            button = tk.Button(
                palette,
                text=label,
                width=10,
                relief="flat",
                bg=color,
                fg="#111111" if value in {"white", "yellow", "cyan"} else "#ffffff",
                activebackground=color,
                command=lambda selected=value: self.set_led_color(selected),
            )
            button.grid(row=index // 4, column=index % 4, padx=4, pady=4)

        ttk.Label(panel, text="Protocol", style="Panel.TLabel").grid(row=3, column=0, sticky="w", pady=(12, 0))
        ttk.Combobox(
            panel,
            textvariable=self.led_protocol_var,
            values=["compact", "rgb-table"],
            width=18,
            state="readonly",
        ).grid(row=3, column=1, sticky="w", padx=(12, 0), pady=(12, 0))
        ttk.Checkbutton(panel, text="Commit", variable=self.led_commit_var).grid(
            row=4, column=1, sticky="w", padx=(12, 0), pady=(8, 0)
        )

        actions = ttk.Frame(panel, style="Panel.TFrame")
        actions.grid(row=5, column=1, sticky="w", padx=(12, 0), pady=(14, 0))
        ttk.Button(actions, text="Apply LED", style="Accent.TButton", command=self.apply_led).grid(
            row=0, column=0, padx=(0, 8)
        )
        ttk.Button(actions, text="Turn Off", command=self.turn_led_off).grid(row=0, column=1)

    def _build_settings_tab(self, tab: ttk.Frame) -> None:
        tab.columnconfigure(1, weight=1)
        panel = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        panel.grid(row=0, column=0, sticky="ew")
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="Timeout ms", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(panel, from_=250, to=5000, increment=250, textvariable=self.timeout_var, width=10).grid(
            row=0, column=1, sticky="w", padx=(12, 0)
        )
        ttk.Label(panel, text="Delay ms", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=(12, 0))
        ttk.Spinbox(panel, from_=0, to=1000, increment=50, textvariable=self.delay_var, width=10).grid(
            row=1, column=1, sticky="w", padx=(12, 0), pady=(12, 0)
        )
        ttk.Button(panel, text="Detect Device", command=self.detect_device).grid(
            row=2, column=1, sticky="w", pady=(14, 0)
        )

    def _build_log(self) -> None:
        frame = ttk.Frame(self, style="Panel.TFrame", padding=8)
        frame.grid(row=3, column=0, sticky="nsew", pady=(14, 0))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self.log_text = tk.Text(
            frame,
            height=8,
            wrap="word",
            relief="flat",
            bg="#ffffff",
            fg="#1d252d",
            font=("Consolas", 9),
        )
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

    def log(self, message: str) -> None:
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")

    def set_led_color(self, color: str) -> None:
        self.led_color_var.set(color)
        self.log(f"Selected LED color: {color}")

    def selected_led_layers(self) -> list[int]:
        layers = [index for index, var in enumerate(self.led_layer_vars, start=1) if var.get()]
        if not layers:
            raise ValueError("Select at least one LED layer.")
        return layers

    def detect_device(self) -> None:
        def work() -> str:
            return led_api.find_keyboard_path(led_api.VID, led_api.PID, led_api.DEFAULT_INTERFACE)

        self._run_async("detect", work)

    def apply_key(self, key_id: int) -> None:
        macro = self.key_vars[key_id - 1].get().strip()
        self._apply_key_assignments([(key_id, macro)])

    def apply_all_keys(self) -> None:
        self._apply_key_assignments([(index, var.get().strip()) for index, var in enumerate(self.key_vars, start=1)])

    def restore_default_keys(self) -> None:
        for index, value in enumerate(("ctrl-c", "ctrl-v", "ctrl-x")):
            self.key_vars[index].set(value)
        self.apply_all_keys()

    def _apply_key_assignments(self, assignments: list[tuple[int, str]]) -> None:
        try:
            packets: list[bytes] = []
            for key_id, macro in assignments:
                packets.extend(
                    key_api.packets_for_assignment(
                        self.key_protocol_var.get(),
                        key_id,
                        self.key_layer_var.get(),
                        macro,
                    )
                )
        except Exception as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return
        self._write_packets("key mapping", packets)

    def apply_led(self) -> None:
        try:
            layers = self.selected_led_layers()
            mode = led_api.mode_value(LED_MODES[self.led_mode_var.get()])
            color = self.led_color_var.get()
            packets: list[bytes] = []
            if self.led_protocol_var.get() == "compact":
                packets.extend(led_api.compact_packet(layer, mode, color) for layer in layers)
                if self.led_commit_var.get():
                    packets.append(led_api.commit_packet())
            else:
                rgb = led_api.parse_color(color)
                packets.extend(led_api.rgb_packet(layer - 1, mode, rgb) for layer in layers)
                if self.led_commit_var.get():
                    packets.append(led_api.commit_packet())
        except Exception as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return
        self._write_packets("LED", packets)

    def turn_led_off(self) -> None:
        self.led_mode_var.set("Off")
        self.led_color_var.set("off")
        self.apply_led()

    def _write_packets(self, label: str, packets: list[bytes]) -> None:
        def work() -> int:
            path = self.device_path or led_api.find_keyboard_path(
                led_api.VID,
                led_api.PID,
                led_api.DEFAULT_INTERFACE,
            )
            count = 0
            handle = led_api.open_device(path)
            try:
                for packet in packets:
                    self.events.put(("log", f"{label}: {packet[:24].hex(' ')} ..."))
                    led_api.write_report(handle, packet, self.timeout_var.get())
                    count += 1
                    if self.delay_var.get() > 0:
                        time.sleep(self.delay_var.get() / 1000)
            finally:
                led_api.kernel32.CloseHandle(handle)
            return count

        self._run_async(label, work)

    def _run_async(self, label: str, func: AsyncWork) -> None:
        self.status_var.set(f"{label}: working")

        def runner() -> None:
            try:
                result = func()
                self.events.put(("done", (label, result)))
            except Exception as exc:
                self.events.put(("error", (label, exc)))

        threading.Thread(target=runner, daemon=True).start()

    def _poll_events(self) -> None:
        while True:
            try:
                kind, payload = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.log(str(payload))
            elif kind == "done":
                label, result = payload  # type: ignore[misc]
                if label == "detect":
                    self.device_path = str(result)
                    self.path_var.set(str(result))
                    self.status_var.set("Connected")
                    self.log("Device detected.")
                else:
                    self.status_var.set(f"{label}: done")
                    self.log(f"{label}: wrote {result} packet(s).")
            elif kind == "error":
                label, exc = payload  # type: ignore[misc]
                self.status_var.set(f"{label}: error")
                self.log(f"{label}: {exc}")
                messagebox.showerror(APP_TITLE, str(exc))
        self.after(100, self._poll_events)


def main() -> None:
    root = tk.Tk()
    app = App(root)
    app.mainloop()


if __name__ == "__main__":
    main()
