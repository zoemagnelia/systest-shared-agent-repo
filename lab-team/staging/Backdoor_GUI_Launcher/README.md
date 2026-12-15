# Backdoor GUI Launcher

A PyQt5-based desktop launcher for opening inverter control backdoor windows
across one or more lab stations. Instead of `cd`-ing into `ControlGUI` and
running `./TARGET_LRU.sh &` for every system, you get a grid of buttons —
each one launches its window as a detached background process and
**automatically positions it** on screen so windows never pile on top of each
other.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Directory structure](#directory-structure)
3. [Quick-start installation](#quick-start-installation)
4. [The `bdgui` command](#the-bdgui-command)
5. [Config file reference](#config-file-reference)
6. [Adding a new lab](#adding-a-new-lab)
7. [Window placement system](#window-placement-system)
8. [Tuning window placement](#tuning-window-placement)
9. [Troubleshooting](#troubleshooting)

---

## Prerequisites

| Package | Purpose | Install |
|---|---|---|
| Python 3.8+ | Runtime | pre-installed on Ubuntu |
| PyQt5 | Launcher GUI | `pip install PyQt5` |
| PyYAML | Config parsing | `pip install pyyaml` |
| xdotool | Window detection & move | `sudo apt install xdotool` |
| wmctrl | EWMH-aware window move (preferred) | `sudo apt install wmctrl` |

> **Window placement is silently skipped** if neither `xdotool` nor `wmctrl`
> is installed. The launcher still works — windows just open wherever the WM
> puts them.

---

## Directory structure

```
Backdoor_GUI_Launcher/
├── bdgui                   ← global CLI entry point (symlink → ~/.local/bin/bdgui)
├── launcher_qt.py          ← shared Qt launcher (used by every lab)
├── README.md               ← this file
│
├── scitl1/                 ← SCITL1 lab
│   ├── config.yaml
│   └── run.sh
│
├── scitl2/                 ← SCITL2 lab
│   ├── config.yaml
│   └── run.sh
│
├── for_fun/                ← designer / luxury mode
│   ├── designer_launcher.py
│   └── run_designer_scitl2.sh
│
└── dev/                    ← legacy (old tkinter launcher + old scripts)
    ├── launcher_gui.py
    ├── launcher_config.yaml  (variants)
    └── …
```

**One shared `launcher_qt.py`** — every lab folder's `run.sh` calls
`../launcher_qt.py` with its own `config.yaml`. To support a new lab, add a
folder with a config and a two-line run script. No Python changes needed.

---

## Quick-start installation

### 1. Clone the repo (or ensure it's already pulled)

```bash
cd ~/Documents
git clone <repo-url> lab-automation   # or: cd lab-automation && git pull
```

### 2. Install Python dependencies

```bash
pip install PyQt5 pyyaml
```

### 3. Install system tools for window placement

```bash
sudo apt install xdotool wmctrl
```

### 4. Install the `bdgui` command

Run once — this symlinks the launcher script into your PATH:

```bash
ln -sf ~/Documents/lab-automation/Backdoor_GUI_Launcher/bdgui ~/.local/bin/bdgui
```

Verify it works from any directory:

```bash
bdgui
# Usage: bdgui [scitl1|scitl2|designer]
```

> `~/.local/bin` is on the default PATH for Ubuntu 20.04+. If `bdgui` isn't
> found after the symlink, add `export PATH="$HOME/.local/bin:$PATH"` to
> `~/.bashrc` and reload with `source ~/.bashrc`.

---

## The `bdgui` command

```bash
bdgui scitl1      # Launch SCITL1 inverter control GUI
bdgui scitl2      # Launch SCITL2 inverter control GUI (CG + Parameter Tool tabs)
bdgui designer    # Launch SCITL2 Maison Inverter designer mode
bdgui             # Print usage
```

The launcher opens as a background process (`&`) so your terminal stays free.

**Button interactions:**

| Action | Result |
|---|---|
| Left-click | Launch window (button turns green) |
| Right-click | Close that specific window |
| Close All | Terminate every open window at once |

---

## Config file reference

Each lab folder contains a `config.yaml`. Full annotated example:

```yaml
# Human-readable station name — shown in the window title and header bar.
station: "SCITL2"

# Absolute or ~-relative path to the ControlGUI checkout that holds the
# TARGET_LRU.sh scripts.  This is the cwd for every launched process.
controlgui_dir: "~/Joby/InverterGUIs/ControlGUI"

# Optional: if present, a second "Parameter Tool" tab is added.
# Comment out or remove this key entirely for single-tool stations (e.g. SCITL1).
parametertool_dir: "~/Joby/InverterGUIs/ParameterTool"

groups:
  # ── QI Inverter groups ────────────────────────────────────────────────────
  # A group whose label matches "QI <number> <A|B>" is rendered in the QI
  # 6×2 matrix at the top of the UI.  ip at the group level is inherited by
  # all buttons; ip at the button level overrides it.
  - label: "QI 1A"
    ip: "192.168.144.35"
    buttons:
      - label: "VP"
        script: "VP.sh"          # filename inside controlgui_dir
        port: 45452              # written into inverter_gui_<port>.ini before launch
      - label: "Tilt"
        script: "tilt.sh"
        port: 45451
      - label: "Pumpfan"
        script: "fanpump.sh"
        port: 45453
      - label: "Prop"
        script: "prop.sh"
        port: 45450

  # ── Control surface groups ────────────────────────────────────────────────
  # Any group whose label does NOT match "QI <n> <A|B>" is rendered as a
  # flat row in the "Control Surfaces" section below the QI matrix.
  - label: "Aileron"
    buttons:
      - label: "1"
        script: "aileron.sh"
        port: 45456
        ip: "192.168.144.20"    # button-level ip overrides group ip
      - label: "2"
        script: "aileron.sh"
        port: 45456
        ip: "192.168.144.21"

  # ── Flat groups (no ip / port) — used on stations like SCITL1 ────────────
  # When port and ip are absent the launcher skips the .ini write and just
  # runs the script directly.
  - label: "Propulsion"
    buttons:
      - label: "Prop 2.0"
        script: "prop_2p0.sh"
      - label: "Prop 2.1"
        script: "prop_2p1.sh"
```

### Key fields summary

| Field | Required | Description |
|---|---|---|
| `station` | No (defaults to `"SCITL2"`) | Shown in title bar and header |
| `controlgui_dir` | Yes | Path to ControlGUI checkout |
| `parametertool_dir` | No | Path to ParameterTool checkout; adds a second tab |
| `groups[].label` | Yes | Group name; `"QI <n> <A\|B>"` triggers the QI matrix layout |
| `groups[].ip` | No | IP shared by all buttons in the group |
| `groups[].buttons[].label` | Yes | Button text |
| `groups[].buttons[].script` | Yes | Filename of the `.sh` script inside `controlgui_dir` |
| `groups[].buttons[].port` | No | INI port number; required for IP pre-population |
| `groups[].buttons[].ip` | No | Overrides group-level IP for this button |

---

## Adding a new lab

1. **Create a folder** for the lab:
   ```bash
   mkdir -p Backdoor_GUI_Launcher/my_lab
   ```

2. **Write `my_lab/config.yaml`** — set `station`, `controlgui_dir`, and
   `groups` based on the scripts that exist in that lab's ControlGUI checkout.
   Find the real path on the target machine:
   ```bash
   find ~ -maxdepth 5 -iname ControlGUI -type d
   ls <that path>/*.sh
   ```

3. **Write `my_lab/run.sh`**:
   ```bash
   #!/usr/bin/env bash
   SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
   python3 "$SCRIPT_DIR/../launcher_qt.py" "$SCRIPT_DIR/config.yaml"
   ```
   Make it executable: `chmod +x my_lab/run.sh`

4. **Add a case to `bdgui`**:
   ```bash
   my_lab)
       python3 "$LAUNCHER_PY" "$LAUNCHER_DIR/my_lab/config.yaml" &
       ;;
   ```

5. **Install the symlink** on the target machine (one-time, same command as setup):
   ```bash
   ln -sf /path/to/lab-automation/Backdoor_GUI_Launcher/bdgui ~/.local/bin/bdgui
   ```

6. **Test a single button** before trusting the full grid:
   ```bash
   bdgui my_lab
   # Click one button, then:
   ps aux | grep <script_name>
   ```
   If `controlgui_dir` is wrong the launcher exits immediately with a clear
   error. If a script filename is wrong, clicking that button shows a dialog
   naming the missing file.

---

## Window placement system

The launcher automatically places every window that opens so they don't pile
on top of each other. It uses a **sequential slot system** with two
independent slot registries — one for Control GUI (CG) windows and one for
Parameter Tool (PT) windows.

### How slots work

Each time a button is clicked, it claims the next free **slot index** from
its tool type's registry. The slot index maps to a fixed, non-overlapping
screen position. When the window closes, the slot is released and its index
is recycled for the next launch.

```
CG slots — fill from the top-left, 2 column-groups × N rows:

  col 0                    col 1
  [main][comp]  gap   [main][comp]   ← slot 0, slot 1
  [main][comp]  gap   [main][comp]   ← slot 2, slot 3
  [main][comp]  gap   [main][comp]   ← slot 4, slot 5

PT slots — fill from the bottom half of the screen downward:

  [PT window ─────────────] [PT window ─────────────]  ← PT 0, PT 1
```

PT windows are always anchored below the CG area (or at `screen_height / 2`,
whichever is lower) so they never overlap with open CG windows.

### Window detection

The launcher uses `xdotool search --onlyvisible --name .` to snapshot visible
window IDs before and after each `Popen` call. Any new window IDs that appear
afterward belong to that launch. The **largest window by area** is treated as
the main window; any additional windows (companion panels, graphs) are placed
at the companion position for that slot.

### Adaptive row height

The first time a window of each tool type is measured, its actual pixel height
is stored and used as the row step for all subsequent slots of that type. This
prevents earlier, taller-than-estimated windows from overlapping the next row.

### Race safety

All detected window IDs are claimed in a global set (`_placed_wids_global`)
the instant they are detected — before any move command is sent. Concurrent
placement threads (from rapid button clicks) skip IDs already in that set,
so two threads never fight over the same window.

### Platform requirements

| Tool | Role |
|---|---|
| `xdotool` | Window discovery and fallback mover |
| `wmctrl` | Primary mover — uses EWMH `_NET_MOVERESIZE_WINDOW`, more reliable under GNOME's compositor |

Both are called in sequence per move: `xdotool windowactivate --sync` first
(lets the WM finish its own initial placement), then `wmctrl -e` twice (the
second call lands cleanly after any compositor race).

---

## Tuning window placement

If your lab's windows are significantly different in size from the defaults,
edit the constants near the top of `launcher_qt.py`:

```python
_EST_MAIN_W = 600   # CG main window estimated width  (px)
_EST_MAIN_H = 380   # CG main window estimated height (px) — updated on first measure
_EST_COMP_W = 220   # CG companion window estimated width
_EST_PT_W   = 900   # PT window estimated width
_EST_PT_H   = 300   # PT window estimated height — updated on first measure
_GAP        = 12    # gap between slot areas (px)
```

**Rules of thumb:**
- Set `_EST_MAIN_H` to the actual window height or slightly above it. If it
  is too small, row N+1 slots start before row N windows finish — causing
  overlap. The adaptive measurement corrects this after the first window, but
  setting it close reduces the "settling" time on launch.
- `_EST_COMP_W` only affects where companion windows land horizontally. If
  companions are consistently cropped, increase this value.
- `_GAP` controls whitespace between slots. 8–16 px works well on 1080p.

---

## Troubleshooting

### `bdgui scitl1` opens nothing / exits immediately
The `controlgui_dir` in that lab's `config.yaml` does not exist on the
current machine. Each lab's config is written for its own machine. Run
`bdgui scitl1` only on SCITL1, `bdgui scitl2` only on SCITL2.

### Windows still overlap after launch
- Check that `xdotool` and `wmctrl` are installed: `which xdotool wmctrl`
- Try increasing `_EST_MAIN_H` in `launcher_qt.py` to match the real window
  height. The adaptive measurement only kicks in after the first window of
  each type appears.
- Some compositors (e.g. KWin) may ignore `wmctrl -e` moves. In that case,
  try disabling compositor effects or installing a different WM.

### Button stays green after the window is closed manually
The launcher polls processes every 1 second. If the process exits cleanly,
the button reverts to grey on the next poll. If the window is killed with
`kill -9` (SIGKILL), the process may linger as a zombie — right-click the
button to send SIGTERM to the process group.

### `ModuleNotFoundError: No module named 'PyQt5'`
Install into the active environment:
```bash
pip install PyQt5
```
If the launcher is run via `bdgui` (which uses the system Python or the
active venv), ensure PyQt5 is installed in the same environment that
`python3` resolves to.

### Script not found dialog on button click
The `script:` value in the config does not match the actual filename inside
`controlgui_dir`. Verify with:
```bash
ls ~/path/to/ControlGUI/*.sh | grep <expected_name>
```
Script filenames are case-sensitive on Linux.

### `bdgui: command not found`
The symlink isn't in PATH. Either:
```bash
ln -sf ~/Documents/lab-automation/Backdoor_GUI_Launcher/bdgui ~/.local/bin/bdgui
```
or add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` and run
`source ~/.bashrc`.
