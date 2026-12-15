#!/usr/bin/env python3
"""Launcher GUI for ControlGUI (and optionally ParameterTool) backdoor windows.

Usage:
    python3 launcher_gui.py [config_file]

    config_file defaults to launcher_config.yaml in the same directory.
    Station-specific configs (launcher_config_scitl1.yaml, etc.) are passed
    by the matching run_<station>.sh entry-point script.

Left-click  → launch; button turns green while the window is open.
Right-click → close that specific window; button reverts to default.
Close All   → kill every open window at once.

If parametertool_dir is set in the config, a second "Parameter Tool" column
is rendered alongside the "Control GUI" column. Otherwise a single-section
layout is used.

Before launching, writes the configured IP into the appropriate .ini file so
the connection field is pre-populated when the GUI opens.
"""

import configparser
import os
import signal
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

import yaml

SCRIPT_DIR      = os.path.dirname(os.path.abspath(__file__))
DESIGNER_SCRIPT = os.path.join(SCRIPT_DIR, "designer_launcher.py")

# Config path: first CLI arg, else launcher_config.yaml next to this script.
CONFIG_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SCRIPT_DIR, "launcher_config.yaml")

ACTIVE_BG = "#5cb85c"
ACTIVE_FG = "white"

# Per-tool ini filename template and the key used to store the host IP.
TOOL_INI = {
    "cg": ("inverter_gui_{port}.ini", "host"),
    "pt": ("last_settings_{port}.ini", "host1"),
}


class LauncherApp(tk.Tk):
    def __init__(self, groups, controlgui_dir, parametertool_dir=None):
        super().__init__()
        self.title("ControlGUI Launcher")
        self.groups = groups
        self.tool_dirs = {"cg": controlgui_dir}
        if parametertool_dir:
            self.tool_dirs["pt"] = parametertool_dir
        self.status_var = tk.StringVar(value="Ready")
        self.button_procs = {}  # btn widget → [proc | None]

        _tmp = tk.Button(self)
        self._default_bg = _tmp.cget("bg")
        self._default_fg = _tmp.cget("fg")
        _tmp.destroy()

        self.create_widgets()
        self._poll_processes()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def create_widgets(self):
        frame = tk.Frame(self, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        dual = "pt" in self.tool_dirs
        tools = list(self.tool_dirs.keys())  # ["cg"] or ["cg", "pt"]

        qi_rows = [
            g for g in self.groups
            if g.get("ip") and not any(b.get("ip") for b in g.get("buttons", []))
        ]
        surface_rows = [g for g in self.groups if g not in qi_rows]

        max_btns = max(len(g.get("buttons", [])) for g in self.groups)

        if dual:
            tk.Label(
                frame, text="Control GUI",
                font=("TkDefaultFont", 11, "bold"), fg="#1a1a1a", anchor="center",
            ).grid(row=0, column=1, columnspan=max_btns, sticky="ew", pady=(0, 6))
            tk.Label(
                frame, text="Parameter Tool",
                font=("TkDefaultFont", 11, "bold"), fg="#1a1a1a", anchor="center",
            ).grid(row=0, column=max_btns + 1, columnspan=max_btns, sticky="ew", pady=(0, 6))

        row = 1 if dual else 0
        for group in qi_rows:
            self._add_group_row(frame, group, row, max_btns, tools)
            row += 1

        tk.Frame(frame, height=2, bg="#cccccc").grid(
            row=row, column=0, columnspan=max_btns * len(tools) + 2, sticky="ew", pady=(6, 6)
        )
        row += 1

        for group in surface_rows:
            self._add_group_row(frame, group, row, max_btns, tools)
            row += 1

        close_frame = tk.Frame(self, padx=10)
        close_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=(0, 8))
        tk.Button(close_frame, text="Close", width=10, command=self.destroy).pack(side=tk.RIGHT, padx=(5, 0))
        tk.Button(close_frame, text="Close All", width=10, command=self.close_all).pack(side=tk.RIGHT, padx=(5, 0))
        if os.path.isfile(DESIGNER_SCRIPT):
            tk.Button(
                close_frame, text="✦ Designer Mode", width=16,
                command=lambda: subprocess.Popen(
                    [sys.executable, DESIGNER_SCRIPT, CONFIG_PATH],
                    start_new_session=True,
                )
            ).pack(side=tk.LEFT)

        status_bar = tk.Label(self, textvariable=self.status_var, anchor="w", relief=tk.SUNKEN, padx=5)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _add_group_row(self, frame, group, row, max_btns, tools):
        group_ip = group.get("ip", "")
        tk.Label(
            frame, text=group["label"],
            font=("TkDefaultFont", 10, "bold"), width=14, anchor="w",
        ).grid(row=row, column=0, padx=(0, 6), pady=4, sticky="w")

        for col_offset, button in enumerate(group.get("buttons", [])):
            script = button["script"]
            port   = button.get("port")
            ip     = button.get("ip") or group_ip

            for tool_idx, tool in enumerate(tools):
                col = col_offset + 1 + tool_idx * max_btns
                left_pad = 20 if (tool == "pt" and col_offset == 0) else 4

                tool_dir         = self.tool_dirs[tool]
                ini_template, hk = TOOL_INI[tool]

                btn = tk.Button(frame, text=button["label"], width=8, height=2)
                btn.grid(row=row, column=col, padx=(left_pad, 4), pady=4, sticky="nsew")

                proc_ref = [None]
                self.button_procs[btn] = proc_ref

                btn.configure(
                    command=lambda s=script, l=button["label"], p=port, i=ip,
                                   td=tool_dir, it=ini_template, hk=hk,
                                   b=btn, pr=proc_ref:
                        self.launch(s, l, p, i, td, it, hk, b, pr)
                )
                btn.bind(
                    "<Button-3>",
                    lambda e, l=button["label"], b=btn, pr=proc_ref:
                        self.close_one(b, pr, l)
                )

    # ------------------------------------------------------------------
    # Process management
    # ------------------------------------------------------------------

    def _write_ini_host(self, tool_dir, port, ip, ini_template, host_key):
        """Write the IP into the tool's per-port .ini, preserving other settings."""
        ini_path = os.path.join(tool_dir, ini_template.format(port=port))
        config = configparser.ConfigParser()
        if os.path.isfile(ini_path):
            config.read(ini_path)
        if "main" not in config:
            config["main"] = {}
        config["main"][host_key] = ip
        with open(ini_path, "w") as f:
            config.write(f)

    def launch(self, script, label, port, ip, tool_dir, ini_template, host_key, btn, proc_ref):
        if proc_ref[0] is not None and proc_ref[0].poll() is None:
            self.status_var.set(f"{label} is already open.")
            return

        script_path = os.path.join(tool_dir, script)
        if not os.path.isfile(script_path):
            messagebox.showerror("Launcher", f"Script not found:\n{script_path}")
            return

        if port and ip:
            try:
                self._write_ini_host(tool_dir, port, ip, ini_template, host_key)
            except OSError as e:
                messagebox.showerror("Launcher", f"Could not write config for {label}:\n{e}")
                return

        try:
            proc = subprocess.Popen(
                ["bash", script_path],
                cwd=tool_dir,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            proc_ref[0] = proc
            self._set_active(btn)
            self.status_var.set(f"Launched {label} → {ip}" if ip else f"Launched {label}")
            print(f"Launched {label}: {script_path}" + (f" → {ip}" if ip else ""))
        except OSError as e:
            messagebox.showerror("Launcher", f"Failed to launch {label}:\n{e}")

    def close_one(self, btn, proc_ref, label):
        proc = proc_ref[0]
        if proc is None or proc.poll() is not None:
            self.status_var.set(f"{label} is not open.")
            return
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            print(f"Closed {label} (pid {proc.pid})")
        except (ProcessLookupError, PermissionError):
            pass
        proc_ref[0] = None
        self._set_inactive(btn)
        self.status_var.set(f"Closed {label}.")

    def close_all(self):
        closed = 0
        for btn, proc_ref in self.button_procs.items():
            proc = proc_ref[0]
            if proc is not None and proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    closed += 1
                    print(f"Closed pid {proc.pid}")
                except (ProcessLookupError, PermissionError):
                    pass
                proc_ref[0] = None
                self._set_inactive(btn)
        self.status_var.set(f"Closed {closed} window(s)." if closed else "No open windows to close.")

    def _poll_processes(self):
        """Check every second whether any process has exited on its own."""
        for btn, proc_ref in self.button_procs.items():
            proc = proc_ref[0]
            if proc is not None and proc.poll() is not None:
                proc_ref[0] = None
                self._set_inactive(btn)
        self.after(1000, self._poll_processes)

    # ------------------------------------------------------------------
    # Button styling
    # ------------------------------------------------------------------

    def _set_active(self, btn):
        btn.configure(bg=ACTIVE_BG, fg=ACTIVE_FG, relief=tk.SUNKEN)

    def _set_inactive(self, btn):
        btn.configure(bg=self._default_bg, fg=self._default_fg, relief=tk.RAISED)


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


if __name__ == "__main__":
    config = load_config()

    controlgui_dir = os.path.expanduser(config["controlgui_dir"])
    if not os.path.isdir(controlgui_dir):
        raise SystemExit(
            f"ControlGUI directory not found: {controlgui_dir}\n"
            f"Edit controlgui_dir in {CONFIG_PATH} for this machine."
        )

    parametertool_dir = config.get("parametertool_dir")
    if parametertool_dir:
        parametertool_dir = os.path.expanduser(parametertool_dir)
        if not os.path.isdir(parametertool_dir):
            raise SystemExit(
                f"ParameterTool directory not found: {parametertool_dir}\n"
                f"Edit parametertool_dir in {CONFIG_PATH} for this machine."
            )

    groups = config.get("groups", [])
    app = LauncherApp(groups, controlgui_dir, parametertool_dir)
    app.mainloop()
