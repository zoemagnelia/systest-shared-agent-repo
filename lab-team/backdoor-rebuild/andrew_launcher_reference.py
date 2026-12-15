#!/usr/bin/env python3
"""InverterGUIs Launcher.

A cross-platform launcher for the common tools in the InverterGUIs repo. It
lets the user:

  * pick the aircraft kinematics variant (2.1A or 2.1B) once, up front, and
  * choose which tools to open and how many instances of each.

The variant choice is applied to every tool that is launched by appending the
``-A`` / ``-B`` flag that the underlying Python GUIs already understand (they
scan ``sys.argv`` for it and set ``IT.aircraft_2p1_variant``).

Rather than shelling out to the per-tool ``.sh`` files (which don't run on
Windows and hard-code ``~/InverterGUIs`` paths), we invoke the underlying
Python entry point directly with the exact same arguments the shell scripts
use. This is why the launcher works identically on Windows, Ubuntu and macOS.

The UI is built with PyQt5 -- the same toolkit every tool in this repo already
depends on -- so the launcher is guaranteed to run anywhere the tools do,
with no extra packages to install.

Run with:  python3 launcher.py   (or one of the wrapper scripts).
"""

import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import time

from PyQt5 import QtCore, QtGui, QtWidgets

# --------------------------------------------------------------------------- #
# Paths / environment
# --------------------------------------------------------------------------- #

# launcher.py lives in <repo>/Inverter_Tools_Launcher/assets/, alongside its
# bundled images; the wrapper scripts live one level up in
# <repo>/Inverter_Tools_Launcher/, so the repo root is two levels above that.
ASSETS_DIR = os.path.dirname(os.path.abspath(__file__))
LAUNCHER_APP_DIR = os.path.dirname(ASSETS_DIR)
REPO_ROOT = os.path.dirname(LAUNCHER_APP_DIR)

IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"

# Official Joby brand palette (primary + relevant secondary colors).
JOBY = {
    "off_white": "#F5F4DF",
    "off_black": "#0E1620",
    "gray": "#CDD0D1",
    "blue": "#007AE5",
    "light_blue": "#7CC3FF",
    "lightest_blue": "#C1DFEF",
    "dark_blue": "#1C3F99",
    "dark_blue_ui": "#083E6F",
    "green": "#00994C",   # success
    "red": "#E64839",     # error / missing
    "orange": "#EB6110",  # accent
    "dark_orange": "#D04C00",
    "muted": "#5A6570",   # secondary text
}


def find_python() -> str:
    """Return the interpreter used to launch the child GUI tools.

    Prefer the interpreter running this launcher (guarantees a consistent
    environment), then fall back to the usual names per platform.
    """
    if sys.executable:
        return sys.executable
    for name in (("python", "py") if IS_WINDOWS else ("python3", "python")):
        found = shutil.which(name)
        if found:
            return found
    return "python3"


PYTHON = find_python()


# --------------------------------------------------------------------------- #
# Tool registry
#
# Each entry mirrors exactly what the corresponding start-script runs. Fields:
#   key     : unique id
#   label   : text shown in the UI
#   subdir  : working directory relative to the repo root
#   script  : Python entry point (run with the detected interpreter)
#   args    : fixed CLI args, taken verbatim from the shell scripts
#   variant : True if the -A/-B kinematics flag should be appended
#   env     : optional per-tool environment overrides (e.g. QT scaling)
#
# LANscope entries are special (a compiled binary) and handled separately.
# --------------------------------------------------------------------------- #

# The five effectors and the UDP port each one listens on (from the .sh files).
EFFECTOR_PORTS = {
    "VP": 45452,
    "prop": 45450,
    "tilt": 45451,
    "aileron": 45456,
    "ruddervator": 45457,
}

# Pumpfan, port 45453 (InverterTools.py's own port-name table spells it
# 'fan/pump', but the canonical name is Pumpfan). Has no target setter in
# the source repo (no fan_targets.sh/fanpump_targets.sh exists), so it's
# handled as its own entries below rather than folded into EFFECTOR_PORTS'
# uniform 5-category loop.
PUMPFAN_PORT = 45453

# ControlGUI temperature-label file per effector.
CONTROL_TEMP_LABELS = {
    "VP": "TemperatureLabelsVP.ini",
    "prop": "TemperatureLabelsProp.ini",
    "tilt": "TemperatureLabelsTilt.ini",
    "aileron": "TemperatureLabelsSmall.ini",
    "ruddervator": "TemperatureLabelsSmall.ini",
}

# ParameterTool: every effector except prop passes this parameter list file.
PARAM_LIST_FILE = "parameter_list_pos_ctrl.txt"

# Base Qt env used by all tools; a couple of Starter tools override the scale.
_QT_ENV = {"QT_AUTO_SCREEN_SCALE_FACTOR": "1", "QT_SCALE_FACTOR": "1"}


def _tool(key, label, subdir, script, args, variant=True, env=None):
    return {
        "key": key,
        "label": label,
        "subdir": subdir,
        "script": script,
        "args": list(args),
        "variant": variant,
        "env": dict(_QT_ENV, **(env or {})),
    }


def build_registry():
    """Return the ordered list of (category_name, [tool, ...]) groups."""
    groups = []

    # -- Monitors ----------------------------------------------------------- #
    groups.append(("Master Monitor", [
        _tool("master_monitor", "Master Monitor",
              "MasterMonitorGUI", "MasterMonitorGUI.py",
              ["-high_dpi_workaround"]),
    ]))
    groups.append(("Actuator Monitor", [
        _tool("actuator_monitor", "Actuator Monitor",
              "ActuatorMonitorGUI", "monitorGUI.py",
              ["-high_dpi_workaround"]),
    ]))

    # -- Limit Setters (net1) ---------------------------------------------- #
    limit = []
    for name, port in EFFECTOR_PORTS.items():
        limit.append(_tool(
            f"limit_{name}", f"{name} limit setter",
            "MultiInverterLimitSetter", "limitSetterGUI.py",
            ["-high_dpi_workaround", "-port", str(port), "-network", "144"]))
    limit.append(_tool(
        "limit_pumpfan", "Pumpfan limit setter",
        "MultiInverterLimitSetter", "limitSetterGUI.py",
        ["-high_dpi_workaround", "-port", str(PUMPFAN_PORT), "-network", "144"]))
    groups.append(("Limit Setters", limit))

    # -- Target Setters ----------------------------------------------------- #
    targets = []
    for name, port in EFFECTOR_PORTS.items():
        targets.append(_tool(
            f"target_{name}", f"{name} target setter",
            "MultiInverterLimitSetter", "targetSetterGUI.py",
            ["-high_dpi_workaround", "-port", str(port)]))
    groups.append(("Target Setters", targets))

    # -- Inverter Starters -------------------------------------------------- #
    starters = []
    for name, port in EFFECTOR_PORTS.items():
        # prop and aileron start scripts use a 2x Qt scale factor.
        env = {"QT_SCALE_FACTOR": "2", "QT_AUTO_SCREEN_SCALE_FACTOR": "2"} \
            if name in ("prop", "aileron") else None
        starters.append(_tool(
            f"starter_{name}", f"{name} starter",
            "MultiInverterStarter", "multiStarter.py",
            ["-high_dpi_workaround", "-port", str(port)], env=env))
    starters.append(_tool(
        "starter_pumpfan", "Pumpfan starter",
        "MultiInverterStarter", "multiStarter.py",
        ["-high_dpi_workaround", "-port", str(PUMPFAN_PORT)]))
    groups.append(("Inverter Starters", starters))

    # -- Parameter Tools ---------------------------------------------------- #
    params = []
    for name, port in EFFECTOR_PORTS.items():
        args = ["-high_dpi_workaround", "-port", str(port)]
        if name != "prop":  # prop.sh has no parameter list file
            args += ["-parameter_list_file", PARAM_LIST_FILE]
        params.append(_tool(
            f"param_{name}", f"{name} parameter tool",
            "ParameterTool", "parameterGUI.py", args))
    params.append(_tool(
        "param_pumpfan", "Pumpfan parameter tool",
        "ParameterTool", "parameterGUI.py",
        ["-high_dpi_workaround", "-port", str(PUMPFAN_PORT),
         "-parameter_list_file", "parameter_list_fan.txt"]))
    groups.append(("Parameter Tools", params))

    # -- Control GUIs ------------------------------------------------------- #
    controls = []
    for name, port in EFFECTOR_PORTS.items():
        controls.append(_tool(
            f"control_{name}", f"{name} control GUI",
            "ControlGUI", "inverter_gui2.py",
            ["-high_dpi_workaround", "-port", str(port),
             "-temperature_label_file", CONTROL_TEMP_LABELS[name]]))
    # fanpump.sh passes no -temperature_label_file; inverter_gui2.py falls
    # back to its own default (TemperatureLabels.ini) in that case.
    controls.append(_tool(
        "control_pumpfan", "Pumpfan control GUI",
        "ControlGUI", "inverter_gui2.py",
        ["-high_dpi_workaround", "-port", str(PUMPFAN_PORT)]))
    groups.append(("Control GUIs", controls))

    return groups


# --------------------------------------------------------------------------- #
# Activity presets
#
# One-click buttons that pre-populate the tool counts below for a named
# activity. Exactly one can be selected at a time. Each preset maps
# registry tool keys (see build_registry(), e.g. "control_VP",
# "starter_fanpump") or LANscope config filenames (see LANSCOPE_CONFIGS,
# e.g. "vp.ini") to the count that activity should set it to; anything not
# listed is reset to 0 when that activity is selected.
# --------------------------------------------------------------------------- #

ACTIVITY_LABELS = [
    ("vp_rom", "VP ROM"),
    ("vp_cal_check", "VP Cal Check"),
    ("vp_backlash_check", "VP Backlash Check"),
    ("tilt_cal_check", "Tilt Cal Check"),
    ("tilt_rom", "Tilt ROM"),
    ("epu_coolant_service", "EPU Coolant Service"),
    ("pumpfan_dir_check", "Pumpfan Dir Check"),
    ("backdoor_spins", "Backdoor Spins"),
    ("sysv", "SysV"),
]

_ALWAYS_ON = {"master_monitor": 1, "actuator_monitor": 1}

# All 6 effectors with a limit setter/starter/parameter tool/control GUI;
# only 5 of these have a target setter (no target_pumpfan exists).
_ALL_EFFECTORS = ["VP", "prop", "tilt", "aileron", "ruddervator", "pumpfan"]
_TARGET_EFFECTORS = ["VP", "prop", "tilt", "aileron", "ruddervator"]


def _preset(*dicts):
    """Merge _ALWAYS_ON (every activity opens Master + Actuator Monitor)
    with any number of {tool_key: count} dicts."""
    out = dict(_ALWAYS_ON)
    for d in dicts:
        out.update(d)
    return out


def _except(effectors, *excluded):
    return [e for e in effectors if e not in excluded]


def _every(prefix, effectors, count=1):
    return {f"{prefix}_{e}": count for e in effectors}


ACTIVITY_PRESETS = {
    "vp_rom": _preset(
        {"limit_VP": 1, "target_VP": 1, "control_VP": 2}),
    "vp_cal_check": _preset(
        {"limit_VP": 1, "target_VP": 1, "control_VP": 2, "param_VP": 2}),
    "vp_backlash_check": _preset(
        {"param_VP": 1, "control_VP": 1, "limit_VP": 1}),
    "tilt_cal_check": _preset(
        {"limit_tilt": 1, "target_tilt": 1, "control_tilt": 2, "param_tilt": 2}),
    "tilt_rom": _preset(
        {"limit_tilt": 1, "target_tilt": 1, "control_tilt": 2}),
    "epu_coolant_service": _preset(
        {"control_prop": 1, "control_pumpfan": 1, "limit_pumpfan": 1}),
    "pumpfan_dir_check": _preset(
        {"control_pumpfan": 1, "limit_pumpfan": 1}),
    "backdoor_spins": _preset(
        _every("limit", _except(_ALL_EFFECTORS, "aileron", "ruddervator")),
        _every("target", _except(_TARGET_EFFECTORS, "aileron", "ruddervator")),
        _every("starter", _except(_ALL_EFFECTORS, "aileron", "ruddervator", "pumpfan")),
        _every("param", _except(_ALL_EFFECTORS, "pumpfan", "aileron", "ruddervator")),
        _every("control", _except(_ALL_EFFECTORS, "pumpfan", "aileron", "ruddervator")),
    ),
    "sysv": _preset(
        _every("limit", _ALL_EFFECTORS),
        _every("param", _except(_ALL_EFFECTORS, "pumpfan")),
        _every("control", _except(_ALL_EFFECTORS, "pumpfan")),
    ),
}


# LANscope config files the user selects from (in LANscope/Compiled).
LANSCOPE_SUBDIR = os.path.join("LANscope", "Compiled")
LANSCOPE_CONFIGS = ["vp.ini", "prop.ini", "prop_sco.ini", "qi.ini",
                    "tilt.ini", "csa.ini"]


def _binary_runs_here(path):
    """True if the executable at *path* matches this OS's binary format.

    The repo ships a Linux ELF (`lanscope`) and a Windows PE (`LANscopeN.exe`)
    but no macOS build, so we must not hand back a binary the OS can't exec
    (that produced the "Exec format error" on macOS).
    """
    try:
        with open(path, "rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    if IS_WINDOWS:
        return magic[:2] == b"MZ"                       # PE / DOS header
    if IS_MAC:
        return magic in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe",
                         b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce",
                         b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca")  # Mach-O
    return magic == b"\x7fELF"                           # Linux/other Unix


def lanscope_binary():
    """Return a LANscope executable that can actually run on this OS, or None."""
    compiled = os.path.join(REPO_ROOT, LANSCOPE_SUBDIR)
    candidates = ["LANscopeN.exe"] if IS_WINDOWS else ["lanscope", "lanscope_no_gui"]
    for c in candidates:
        path = os.path.join(compiled, c)
        if os.path.exists(path) and _binary_runs_here(path):
            return path
    return None


# --------------------------------------------------------------------------- #
# Launching
# --------------------------------------------------------------------------- #

def _spawn(cmd, cwd, env_overrides, procs=None):
    """Start a detached child process so it outlives the launcher.

    If *procs* (a list) is given, the resulting Popen is appended to it so
    the caller can later find/terminate it (e.g. Quit closing everything).
    """
    env = os.environ.copy()
    env.update(env_overrides or {})

    kwargs = {"cwd": cwd, "env": env}
    if IS_WINDOWS:
        # Detach into its own process group / console.
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, **kwargs)
    if procs is not None:
        procs.append(proc)
    return proc


def launch_tool(tool, variant, count, procs=None):
    """Launch *count* instances of *tool*. Returns (launched, error_or_None)."""
    cwd = os.path.join(REPO_ROOT, tool["subdir"])
    script = os.path.join(cwd, tool["script"])
    if not os.path.exists(script):
        return 0, f"missing script: {os.path.relpath(script, REPO_ROOT)}"

    cmd = [PYTHON, tool["script"]] + tool["args"]
    if tool["variant"]:
        cmd.append("-A" if variant == "A" else "-B")

    launched = 0
    for _ in range(count):
        try:
            _spawn(cmd, cwd, tool["env"], procs=procs)
            launched += 1
        except Exception as exc:  # noqa: BLE001 - surface any spawn failure
            return launched, str(exc)
    return launched, None


def launch_lanscope(config, count, procs=None):
    """Launch *count* instances of LANscope with the given config .ini."""
    binary = lanscope_binary()
    if binary is None:
        return 0, "LANscope binary not found for this platform"
    cwd = os.path.join(REPO_ROOT, LANSCOPE_SUBDIR)

    if not IS_WINDOWS and not os.access(binary, os.X_OK):
        return 0, (f"{os.path.basename(binary)} isn't marked executable. "
                   f"Run: chmod +x {binary}")

    cmd = [binary, "-c", config]
    launched = 0
    for _ in range(count):
        try:
            _spawn(cmd, cwd, _QT_ENV, procs=procs)
            launched += 1
        except Exception as exc:  # noqa: BLE001
            return launched, str(exc)
    return launched, None


def hero_image_path():
    """Path to the decorative aircraft photo for the header, or None."""
    for name in ("joby_hero.jpg", "joby_hero.jpeg", "joby_hero.png"):
        path = os.path.join(ASSETS_DIR, name)
        if os.path.exists(path):
            return path
    return None


def open_in_file_manager(path):
    """Open *path* in the OS file manager (best effort)."""
    try:
        if IS_WINDOWS:
            os.startfile(path)  # noqa: S606 - intended shell open
        elif IS_MAC:
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except Exception:  # noqa: BLE001
        return False


# --------------------------------------------------------------------------- #
# Dependencies
#
# The third-party packages every launcher tool needs, as
# (import name, pip package, brew formula or None, note). The import name is
# what we probe to decide whether it's already installed; pip is the primary
# installer, with Homebrew as a per-package fallback (macOS/Linux only) when
# pip fails and a formula actually exists.
# --------------------------------------------------------------------------- #

REQUIREMENTS = [
    ("PyQt5", "PyQt5", "pyqt@5",
     "GUI toolkit — used by every tool (and this launcher)"),
    ("numpy", "numpy", "numpy", "Numerics — InverterTools and most tools"),
    ("scipy", "scipy", "scipy", "Kinematics math — InverterTools"),
    ("pandas", "pandas", None,
     "LANscope/Compiled/PlotLanscope.py plotting script"),
    ("plotly", "plotly", None,
     "LANscope/Compiled/PlotLanscope.py plotting script"),
]

# Packages required to launch any of the registry's GUI tools (every entry
# in count_spins). LANscope launches the compiled binary directly and needs
# none of these; pandas/plotly are only for the standalone PlotLanscope.py
# script, which nothing here launches, so they're deliberately excluded.
TOOL_REQUIRED_IMPORTS = ("PyQt5", "numpy", "scipy")


def dependency_status():
    """Return [(import_name, pip_name, brew_name, note, installed_bool), ...]."""
    import importlib.util
    rows = []
    for import_name, pip_name, brew_name, note in REQUIREMENTS:
        try:
            installed = importlib.util.find_spec(import_name) is not None
        except (ImportError, ValueError):
            installed = False
        rows.append((import_name, pip_name, brew_name, note, installed))
    return rows


def _pip_module_usable():
    """True if `PYTHON -m pip` actually works on this machine."""
    try:
        result = subprocess.run(
            [PYTHON, "-m", "pip", "--version"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def pip_base_command():
    """Base command used to invoke pip on this machine.

    Prefers "<this interpreter> -m pip", which guarantees pip installs into
    the exact interpreter the tools run with. Some machines ship a Python
    without the pip module wired up that way, so fall back to a standalone
    pip3 (preferred — unambiguously Python 3) or pip executable on PATH.
    """
    if _pip_module_usable():
        return [PYTHON, "-m", "pip"]
    for name in ("pip3", "pip"):
        found = shutil.which(name)
        if found:
            return [found]
    return [PYTHON, "-m", "pip"]  # best-effort; surfaces a clear error


def pip_install_command(pip_names):
    """Build the pip command used to install *pip_names* on this machine."""
    return pip_base_command() + ["install", "--upgrade"] + list(pip_names)


def brew_available():
    """True if Homebrew can be used as an install fallback on this machine."""
    return not IS_WINDOWS and shutil.which("brew") is not None


def brew_install_command(brew_names):
    return ["brew", "install"] + list(brew_names)


# --------------------------------------------------------------------------- #
# GUI
# --------------------------------------------------------------------------- #

class InstallWorker(QtCore.QThread):
    """Installs packages with pip; falls back to Homebrew per-package when
    pip fails and a formula actually exists (macOS/Linux only).
    """

    line = QtCore.pyqtSignal(str)
    finished_all = QtCore.pyqtSignal()

    def __init__(self, rows, parent=None):
        """*rows*: list of (import_name, pip_name, brew_name_or_None)."""
        super().__init__(parent)
        self.rows = rows

    def _run_stream(self, cmd):
        self.line.emit("$ " + " ".join(cmd) + "\n")
        try:
            # cwd is pinned outside the repo: pip/brew take only package/
            # formula names, never a repo path, but this guarantees neither
            # can incidentally drop build artifacts inside the repo
            # regardless of where the launcher itself was started from.
            proc = subprocess.Popen(
                cmd, cwd=tempfile.gettempdir(),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1)
        except Exception as exc:  # noqa: BLE001
            self.line.emit(f"Failed to start: {exc}\n")
            return 1
        for out_line in proc.stdout:
            self.line.emit(out_line)
        proc.wait()
        return proc.returncode

    def run(self):
        import importlib.util

        pip_names = [pip for _imp, pip, _brew in self.rows]
        code = self._run_stream(pip_install_command(pip_names))

        if code != 0:
            still_missing = []
            for imp, pip, brew in self.rows:
                try:
                    ok = importlib.util.find_spec(imp) is not None
                except (ImportError, ValueError):
                    ok = False
                if not ok:
                    still_missing.append((imp, pip, brew))

            if still_missing:
                names = ", ".join(imp for imp, _p, _b in still_missing)
                self.line.emit(f"\npip exited with code {code}. Still "
                               f"missing: {names}\n")
                brewable = [b for _i, _p, b in still_missing if b]
                unbrewable = [i for i, _p, b in still_missing if not b]

                if brewable and brew_available():
                    if "pyqt@5" in brewable:
                        self.line.emit(
                            "Note: Homebrew's PyQt5 formula (pyqt@5) is "
                            "deprecated/EOL; the newer 'pyqt' formula is "
                            "PyQt6, which the tools can't use (they import "
                            "PyQt5 specifically).\n")
                    self.line.emit("\nFalling back to Homebrew for: "
                                   + ", ".join(brewable) + "\n")
                    self._run_stream(brew_install_command(brewable))
                    self.line.emit(
                        "\nNote: Homebrew installs into its own Python, "
                        "which may not be the interpreter the tools run "
                        "with. Re-checking status below either way.\n")
                elif brewable:
                    self.line.emit(
                        "\nHomebrew fallback unavailable on this machine — "
                        "can't install: " + ", ".join(brewable) + "\n")

                if unbrewable:
                    self.line.emit(
                        "\nNo Homebrew formula exists for: "
                        + ", ".join(unbrewable)
                        + " — these need pip (check network/permissions "
                        "and retry).\n")

        self.finished_all.emit()


class DependencyDialog(QtWidgets.QDialog):
    """Prompt that shows dependency status and installs what's missing."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Py Tool Installer")
        self.resize(560, 460)
        self.worker = None

        lay = QtWidgets.QVBoxLayout(self)

        intro = QtWidgets.QLabel(
            "These packages are required by the tools this launcher opens, "
            "plus the LANscope plotting script in LANscope/Compiled. Install "
            f"anything marked missing onto this machine "
            f"(Python: {os.path.basename(PYTHON)}).")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.table = QtWidgets.QTreeWidget()
        self.table.setHeaderLabels(["Package", "Status", "Purpose"])
        self.table.setRootIsDecorated(False)
        self.table.setColumnWidth(0, 110)
        self.table.setColumnWidth(1, 110)
        lay.addWidget(self.table, stretch=1)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Installation output will appear here…")
        self.log.setMaximumHeight(150)
        lay.addWidget(self.log)

        btn_row = QtWidgets.QHBoxLayout()
        self.status_lbl = QtWidgets.QLabel("")
        btn_row.addWidget(self.status_lbl)
        btn_row.addStretch(1)

        self.install_missing_btn = QtWidgets.QPushButton("Install missing")
        self.install_missing_btn.clicked.connect(self._install_missing)
        btn_row.addWidget(self.install_missing_btn)

        self.reinstall_btn = QtWidgets.QPushButton("Reinstall all")
        self.reinstall_btn.clicked.connect(self._install_all)
        btn_row.addWidget(self.reinstall_btn)

        close_btn = QtWidgets.QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        self._refresh()

    def _refresh(self):
        self.table.clear()
        missing = 0
        for import_name, _pip, _brew, note, installed in dependency_status():
            item = QtWidgets.QTreeWidgetItem(
                [import_name,
                 "installed" if installed else "missing",
                 note])
            item.setForeground(1, QtGui.QColor(
                JOBY["green"] if installed else JOBY["red"]))
            self.table.addTopLevelItem(item)
            if not installed:
                missing += 1
        self.install_missing_btn.setEnabled(missing > 0)
        if missing == 0:
            self.status_lbl.setText("All dependencies are installed.")
            self.status_lbl.setStyleSheet("color: %s;" % JOBY["green"])
        else:
            self.status_lbl.setText(f"{missing} package(s) missing.")
            self.status_lbl.setStyleSheet("color: %s;" % JOBY["red"])

    def _install_missing(self):
        rows = [(imp, pip, brew) for imp, pip, brew, _n, installed
                in dependency_status() if not installed]
        self._run_install(rows)

    def _install_all(self):
        rows = [(imp, pip, brew) for imp, pip, brew, _n, _i
                in dependency_status()]
        self._run_install(rows)

    def _run_install(self, rows):
        if not rows or self.worker is not None:
            return
        names = [pip for _imp, pip, _brew in rows]
        confirm = QtWidgets.QMessageBox.question(
            self, "Install dependencies",
            "Install the following?\n\n  " + "\n  ".join(names) +
            "\n\npip runs first; if it fails, Homebrew is tried as a "
            "fallback on macOS/Linux for packages it can provide.",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        if confirm != QtWidgets.QMessageBox.Yes:
            return

        self.log.clear()
        self._set_busy(True)
        self.worker = InstallWorker(rows, self)
        self.worker.line.connect(self._append_log)
        self.worker.finished_all.connect(self._install_done)
        self.worker.start()

    def _append_log(self, text):
        self.log.moveCursor(QtGui.QTextCursor.End)
        self.log.insertPlainText(text)
        self.log.moveCursor(QtGui.QTextCursor.End)

    def _install_done(self):
        self.worker = None
        self._set_busy(False)
        self._append_log("\nFinished.\n")
        self._refresh()

    def _set_busy(self, busy):
        self.install_missing_btn.setEnabled(not busy)
        self.reinstall_btn.setEnabled(not busy)


class DenialDialog(QtWidgets.QDialog):
    """Shown when the operator answers 'No' to the qualification gate.

    Martin looks on while a self-destruct countdown runs, then the launcher
    exits.
    """

    def __init__(self, seconds=5, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Not qualified")
        self.remaining = seconds

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(16)

        def add_face(fname):
            path = os.path.join(ASSETS_DIR, fname)
            if not os.path.exists(path):
                return
            pm = QtGui.QPixmap(path)
            if pm.isNull():
                return
            pic = QtWidgets.QLabel()
            pic.setPixmap(pm.scaledToHeight(
                220, QtCore.Qt.SmoothTransformation))
            lay.addWidget(pic, 0, QtCore.Qt.AlignTop)

        add_face("martin_headshot.png")

        right = QtWidgets.QVBoxLayout()
        right.setSpacing(6)

        msg = QtWidgets.QLabel("Haha! Go find someone qualified.")
        mf = msg.font(); mf.setBold(True); mf.setPointSize(mf.pointSize() + 8)
        msg.setFont(mf)
        msg.setWordWrap(True)
        msg.setAlignment(QtCore.Qt.AlignCenter)
        msg.setStyleSheet("color: %s;" % JOBY["off_black"])
        right.addWidget(msg)

        right.addStretch(1)
        self.countdown = QtWidgets.QLabel()
        cf = self.countdown.font()
        cf.setPointSize(cf.pointSize() + 5)
        cf.setBold(True)
        self.countdown.setFont(cf)
        self.countdown.setAlignment(QtCore.Qt.AlignCenter)
        self.countdown.setStyleSheet("color: %s;" % JOBY["orange"])
        right.addWidget(self.countdown)
        right.addStretch(1)

        lay.addLayout(right, 1)
        add_face("omid_headshot.png")
        self.setMinimumWidth(800)

        self._render()
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _render(self):
        self.countdown.setText("Self-destructing in %d…" % self.remaining)

    def _tick(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.timer.stop()
            self._play_explosion()
        else:
            self._render()

    def _play_explosion(self):
        """Shake, flash, then grow-and-fade the window before closing -- a
        cheap 'pretend explosion' for the self-destruct countdown."""
        orig_pos = self.pos()
        orig_geo = self.geometry()

        self._flash_count = 0
        self._flash_timer = QtCore.QTimer(self)
        self._flash_timer.timeout.connect(self._toggle_flash)
        self._flash_timer.start(70)

        shake = QtCore.QPropertyAnimation(self, b"pos", self)
        shake.setDuration(500)
        steps = 12
        for i in range(steps + 1):
            t = i / steps
            if i in (0, steps):
                shake.setKeyValueAt(t, orig_pos)
            else:
                shake.setKeyValueAt(t, orig_pos + QtCore.QPoint(
                    random.randint(-9, 9), random.randint(-9, 9)))

        center = orig_geo.center()
        end_rect = QtCore.QRect(
            0, 0, int(orig_geo.width() * 1.7), int(orig_geo.height() * 1.7))
        end_rect.moveCenter(center)

        grow = QtCore.QPropertyAnimation(self, b"geometry", self)
        grow.setDuration(320)
        grow.setStartValue(orig_geo)
        grow.setEndValue(end_rect)
        grow.setEasingCurve(QtCore.QEasingCurve.OutQuad)

        fade = QtCore.QPropertyAnimation(self, b"windowOpacity", self)
        fade.setDuration(320)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)

        boom = QtCore.QParallelAnimationGroup(self)
        boom.addAnimation(grow)
        boom.addAnimation(fade)

        seq = QtCore.QSequentialAnimationGroup(self)
        seq.addAnimation(shake)
        seq.addAnimation(boom)
        seq.finished.connect(self._finish_explosion)
        self._explosion_anim = seq  # keep a reference so it isn't GC'd mid-play
        seq.start()

    def _toggle_flash(self):
        self._flash_count += 1
        if self._flash_count > 7:
            self._flash_timer.stop()
            self.setStyleSheet("")
            return
        if self._flash_count % 2:
            self.setStyleSheet("background: %s;" % JOBY["orange"])
        else:
            self.setStyleSheet("")

    def _finish_explosion(self):
        self._flash_timer.stop()
        self.setStyleSheet("")
        self.accept()


class LauncherWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("InverterGUIs Launcher")
        self.resize(560, 720)
        # The activity-preset grid uses fixed-size tiles that need this much
        # width to lay out 3 across without a horizontal scrollbar.
        self.setMinimumWidth(560)

        self.count_spins = {}          # tool key  -> QSpinBox
        self.lanscope_spins = {}       # ini name  -> QSpinBox
        self.spawned_procs = []        # every Popen from a launched tool

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        outer = QtWidgets.QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_accent_bar())
        outer.addWidget(self._build_header())
        outer.addWidget(self._build_scroll_area(), stretch=1)
        outer.addWidget(self._build_footer())

    # -- top accent bar: Joby blue with an orange segment ------------------- #
    def _build_accent_bar(self):
        bar = QtWidgets.QWidget()
        bar.setFixedHeight(5)
        h = QtWidgets.QHBoxLayout(bar)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        blue = QtWidgets.QFrame()
        blue.setStyleSheet("background: %s;" % JOBY["blue"])
        orange = QtWidgets.QFrame()
        orange.setStyleSheet("background: %s;" % JOBY["orange"])
        h.addWidget(blue, 7)
        h.addWidget(orange, 3)
        return bar

    # -- header: variant selection ----------------------------------------- #
    def _build_header(self):
        box = QtWidgets.QWidget()
        box.setObjectName("Header")
        lay = QtWidgets.QVBoxLayout(box)
        lay.setContentsMargins(14, 12, 14, 10)

        # Top row: Joby Flight Test logo (left), decorative aircraft photo
        # (right corner).
        top = QtWidgets.QHBoxLayout()
        logo_path = os.path.join(ASSETS_DIR, "joby_flight_test_logo.png")
        if os.path.exists(logo_path):
            pix = QtGui.QPixmap(logo_path)
            if not pix.isNull():
                logo = QtWidgets.QLabel()
                logo.setPixmap(pix.scaledToHeight(
                    46, QtCore.Qt.SmoothTransformation))
                top.addWidget(logo, 0, QtCore.Qt.AlignVCenter)
                # Easter egg: hover the logo ~2s to reveal a hidden message.
                self._install_hover_egg(logo, "Start the shitshow")

        top.addStretch(1)

        hero = hero_image_path()
        if hero:
            hpix = QtGui.QPixmap(hero)
            if not hpix.isNull():
                photo = QtWidgets.QLabel()
                photo.setPixmap(hpix.scaledToHeight(
                    58, QtCore.Qt.SmoothTransformation))
                photo.setToolTip("Joby Aviation")
                top.addWidget(photo, 0,
                              QtCore.Qt.AlignVCenter | QtCore.Qt.AlignRight)
        lay.addLayout(top)
        lay.addSpacing(6)

        title = QtWidgets.QLabel("Aircraft kinematics variant")
        f = title.font(); f.setBold(True); f.setPointSize(f.pointSize() + 1)
        title.setFont(f)
        title.setStyleSheet("color: %s;" % JOBY["blue"])
        lay.addWidget(title)

        hint = QtWidgets.QLabel("Applied to every tool you launch below.")
        hint.setStyleSheet("color: %s;" % JOBY["muted"])
        lay.addWidget(hint)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(10)
        self.variant_group = QtWidgets.QButtonGroup(self)
        self.btn_a = QtWidgets.QPushButton("2.1A")
        self.btn_b = QtWidgets.QPushButton("2.1B")
        # Sized to match the orange section-header accent ticks: about as
        # tall as one (34px), about twice as wide (68px).
        for btn in (self.btn_a, self.btn_b):
            btn.setObjectName("VariantButton")
            btn.setCheckable(True)
            btn.setFixedSize(68, 34)
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            f = btn.font(); f.setBold(True)
            btn.setFont(f)
            self.variant_group.addButton(btn)
        self.btn_b.setChecked(True)
        row.addWidget(self.btn_a)
        row.addWidget(self.btn_b)
        row.addStretch(1)
        lay.addLayout(row)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        lay.addWidget(line)
        return box

    # -- scrollable tool list ---------------------------------------------- #
    def _build_scroll_area(self):
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)

        content = QtWidgets.QWidget()
        self.list_layout = QtWidgets.QVBoxLayout(content)
        self.list_layout.setContentsMargins(14, 6, 14, 6)
        self.list_layout.setSpacing(2)

        self._add_activity_presets()

        for name, tools in build_registry():
            self._add_group_header(name)
            for tool in tools:
                extra = None
                if tool["key"] == "master_monitor":
                    # start_big.sh == start.sh with QT_SCALE_FACTOR=2;
                    # applied at launch, not stored in the registry entry.
                    self.master_monitor_big = QtWidgets.QCheckBox("Large")
                    self.master_monitor_big.setToolTip(
                        "Unchecked: standard size (start.sh). "
                        "Checked: large size (start_big.sh, QT_SCALE_FACTOR=2).")
                    extra = self.master_monitor_big
                self.count_spins[tool["key"]] = self._add_tool_row(
                    tool["label"], extra_widget=extra)

        self._add_lanscope_group()
        self.list_layout.addStretch(1)

        scroll.setWidget(content)
        return scroll

    def _add_activity_presets(self):
        self._add_group_header(
            "Select an activity to pre-populate the selections below!")

        grid_wrap = QtWidgets.QWidget()
        grid = QtWidgets.QGridLayout(grid_wrap)
        grid.setContentsMargins(0, 4, 0, 4)
        grid.setSpacing(6)

        # Not exclusive: exclusivity is handled manually in
        # _on_activity_selected so clicking the already-selected activity
        # can deselect it (a native exclusive QButtonGroup won't allow
        # unchecking the sole checked button by clicking it again).
        self.activity_group = QtWidgets.QButtonGroup(self)
        self.activity_group.setExclusive(False)
        self.activity_buttons = {}

        for i, (key, label) in enumerate(ACTIVITY_LABELS):
            btn = QtWidgets.QPushButton(label)
            btn.setObjectName("VariantButton")  # same selectable-tile look
            btn.setCheckable(True)
            btn.setFixedSize(160, 32)
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            f = btn.font(); f.setBold(True); f.setPointSize(9)
            btn.setFont(f)
            btn.clicked.connect(
                lambda checked, k=key: self._on_activity_selected(k))
            self.activity_group.addButton(btn)
            self.activity_buttons[key] = btn
            grid.addWidget(btn, i // 3, i % 3)

        self.list_layout.addWidget(grid_wrap)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        line.setContentsMargins(0, 10, 0, 0)
        self.list_layout.addWidget(line)

    def _on_activity_selected(self, key):
        """Reset every tool count to 0, then apply the selected activity's
        preset counts on top (see ACTIVITY_PRESETS). Clicking the already-
        selected activity again deselects it and just clears everything."""
        clicked_btn = self.activity_buttons[key]
        if clicked_btn.isChecked():
            for other_key, other_btn in self.activity_buttons.items():
                if other_key != key:
                    other_btn.setChecked(False)
            preset = ACTIVITY_PRESETS.get(key, {})
        else:
            preset = {}

        for tool_key, spin in self.count_spins.items():
            spin.setValue(preset.get(tool_key, 0))
        for ini_key, spin in self.lanscope_spins.items():
            spin.setValue(preset.get(ini_key, 0))

    def _add_group_header(self, name):
        # Gap before a new section lives here, outside the label, so the
        # label's own box stays symmetric and its accent tick (which spans
        # the full box) stays vertically centered on the text.
        self.list_layout.addSpacing(8)
        lbl = QtWidgets.QLabel(name)
        f = lbl.font(); f.setBold(True); f.setPointSize(f.pointSize() + 1)
        lbl.setFont(f)
        lbl.setContentsMargins(0, 2, 0, 2)
        lbl.setStyleSheet(
            "color: %s; border-left: 3px solid %s; padding-left: 7px;"
            % (JOBY["blue"], JOBY["orange"]))
        self.list_layout.addWidget(lbl)

    def _add_tool_row(self, label, enabled=True, extra_widget=None):
        row = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(row)
        h.setContentsMargins(4, 0, 0, 0)
        name = QtWidgets.QLabel(label)
        h.addWidget(name)
        if extra_widget is not None:
            h.addSpacing(8)
            h.addWidget(extra_widget)
        h.addStretch(1)
        h.addWidget(QtWidgets.QLabel("count:"))
        spin = QtWidgets.QSpinBox()
        spin.setRange(0, 99)
        spin.setFixedWidth(66)
        spin.setEnabled(enabled)
        h.addWidget(spin)
        self.list_layout.addWidget(row)
        return spin

    def _add_lanscope_group(self):
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        line.setContentsMargins(0, 10, 0, 0)
        self.list_layout.addWidget(line)

        self.list_layout.addSpacing(8)
        header = QtWidgets.QWidget()
        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(0, 2, 0, 2)
        title = QtWidgets.QLabel("LANscope Essentials")
        f = title.font(); f.setBold(True); f.setPointSize(f.pointSize() + 1)
        title.setFont(f)
        title.setStyleSheet(
            "color: %s; border-left: 3px solid %s; padding-left: 7px;"
            % (JOBY["blue"], JOBY["orange"]))
        hl.addWidget(title)
        hl.addStretch(1)
        open_btn = QtWidgets.QPushButton("Open Compiled folder")
        open_btn.clicked.connect(self._open_lanscope_folder)
        hl.addWidget(open_btn)
        self.list_layout.addWidget(header)

        has_binary = lanscope_binary() is not None
        if not has_binary:
            text = ("Note: LANscope incompatible with macOS" if IS_MAC
                    else "LANscope binary not found for this OS — configs disabled.")
            warn = QtWidgets.QLabel(text)
            warn.setStyleSheet(
                "color: %s; font-weight: 600;" % JOBY["red"])
            self.list_layout.addWidget(warn)

        for ini in LANSCOPE_CONFIGS:
            self.lanscope_spins[ini] = self._add_tool_row(ini, enabled=has_binary)

    # -- footer: launch / quit --------------------------------------------- #
    def _build_footer(self):
        box = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(box)
        lay.setContentsMargins(14, 8, 14, 12)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        lay.addWidget(line)

        row = QtWidgets.QHBoxLayout()
        self.status = QtWidgets.QLabel("")
        row.addWidget(self.status)
        row.addStretch(1)

        deps_btn = QtWidgets.QPushButton("Py Tools")
        deps_btn.setToolTip("Check and install the Python packages the tools "
                            "need (PyQt5, numpy, scipy, pandas, plotly).")
        deps_btn.clicked.connect(self.open_dependencies)
        row.addWidget(deps_btn)

        clear_btn = QtWidgets.QPushButton("Clear")
        clear_btn.setToolTip("Reset every tool count to 0 and deselect any "
                             "chosen activity.")
        clear_btn.clicked.connect(self.on_clear)
        row.addWidget(clear_btn)

        launch_btn = QtWidgets.QPushButton("Launch")
        launch_btn.setObjectName("LaunchButton")
        launch_btn.setDefault(True)
        launch_btn.clicked.connect(self.on_launch)
        row.addWidget(launch_btn)
        # Easter egg: hover Launch ~2s to reveal the same hidden message.
        self._install_hover_egg(launch_btn, "Start the shitshow")

        quit_btn = QtWidgets.QPushButton("Quit")
        quit_btn.clicked.connect(self.on_quit)
        row.addWidget(quit_btn)

        lay.addLayout(row)
        return box

    # -- actions ------------------------------------------------------------ #
    def _variant(self):
        return "A" if self.btn_a.isChecked() else "B"

    def _install_hover_egg(self, widget, message, delay_ms=2000):
        """Show *message* as a tooltip after the mouse dwells on *widget*
        for delay_ms; hide it on leave. Powers hidden hover easter eggs."""
        if not hasattr(self, "_hover_eggs"):
            self._hover_eggs = {}
        timer = QtCore.QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(delay_ms)
        timer.timeout.connect(lambda: self._show_hover_egg(widget, message))
        self._hover_eggs[widget] = timer
        widget.installEventFilter(self)

    def _show_hover_egg(self, widget, message):
        pos = widget.mapToGlobal(widget.rect().bottomLeft())
        QtWidgets.QToolTip.showText(pos, message, widget)

    def eventFilter(self, obj, event):
        timer = getattr(self, "_hover_eggs", {}).get(obj)
        if timer is not None:
            if event.type() == QtCore.QEvent.Enter:
                timer.start()
            elif event.type() == QtCore.QEvent.Leave:
                timer.stop()
                QtWidgets.QToolTip.hideText()
        return super().eventFilter(obj, event)

    def open_dependencies(self):
        DependencyDialog(self).exec_()

    def _require_or_prompt(self, required_imports, context):
        """If any of *required_imports* isn't installed, offer to open the
        installer. Returns True if everything needed is already present.
        """
        installed = {imp: ok for imp, _p, _b, _n, ok in dependency_status()}
        missing = [imp for imp in required_imports if not installed.get(imp)]
        if not missing:
            return True
        resp = QtWidgets.QMessageBox.question(
            self, "Missing dependencies",
            context + "\n\n  " + ", ".join(missing) +
            "\n\nOpen the installer now?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.Yes)
        if resp == QtWidgets.QMessageBox.Yes:
            self.open_dependencies()
        return False

    def _open_lanscope_folder(self):
        path = os.path.join(REPO_ROOT, LANSCOPE_SUBDIR)
        if not open_in_file_manager(path):
            QtWidgets.QMessageBox.warning(self, "Launcher",
                                          f"Couldn't open:\n{path}")

    def on_clear(self):
        for btn in self.activity_buttons.values():
            btn.setChecked(False)
        for spin in self.count_spins.values():
            spin.setValue(0)
        for spin in self.lanscope_spins.values():
            spin.setValue(0)
        self.status.setText("Cleared.")
        self.status.setStyleSheet("color: %s;" % JOBY["muted"])

    def on_quit(self):
        running = [p for p in self.spawned_procs if p.poll() is None]
        if running:
            resp = QtWidgets.QMessageBox.question(
                self, "Quit",
                f"This will also close {len(running)} running tool "
                "window(s). Continue?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No)
            if resp != QtWidgets.QMessageBox.Yes:
                return
            survivors = self._shutdown_procs(running)
            if survivors:
                QtWidgets.QMessageBox.warning(
                    self, "Quit — some tools wouldn't close",
                    "%d tool window(s) ignored both a close request and a "
                    "force kill. You may need to close them manually."
                    % len(survivors))
        self.close()

    def _shutdown_procs(self, procs, grace_seconds=3.0):
        """SIGTERM *procs*, wait up to grace_seconds, then SIGKILL any
        stragglers. Returns processes that survived even that."""
        def _signal(proc, method):
            try:
                getattr(proc, method)()
            except Exception:  # noqa: BLE001 - already exited, races, etc.
                pass

        for proc in procs:
            _signal(proc, "terminate")

        deadline = time.monotonic() + grace_seconds
        while time.monotonic() < deadline:
            if all(p.poll() is not None for p in procs):
                return []
            # Keep the UI responsive while we wait out the grace period.
            QtWidgets.QApplication.processEvents()
            time.sleep(0.05)

        stubborn = [p for p in procs if p.poll() is None]
        for proc in stubborn:
            _signal(proc, "kill")

        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            if all(p.poll() is not None for p in stubborn):
                return []
            QtWidgets.QApplication.processEvents()
            time.sleep(0.05)
        return [p for p in stubborn if p.poll() is None]

    def on_launch(self):
        wants_gui_tool = any(spin.value() > 0
                             for spin in self.count_spins.values())
        if wants_gui_tool and not self._require_or_prompt(
                TOOL_REQUIRED_IMPORTS,
                "Some packages required to launch these tools are missing "
                "on this machine:"):
            return

        variant = self._variant()
        registry = {t["key"]: t for _, tools in build_registry() for t in tools}

        total = 0
        errors = []

        for key, spin in self.count_spins.items():
            count = spin.value()
            if count <= 0:
                continue
            tool = registry[key]
            if key == "master_monitor" and self.master_monitor_big.isChecked():
                tool = dict(tool, env=dict(
                    tool["env"], QT_SCALE_FACTOR="2",
                    QT_AUTO_SCREEN_SCALE_FACTOR="2"))
            launched, err = launch_tool(tool, variant, count,
                                        procs=self.spawned_procs)
            total += launched
            if err:
                errors.append(f"{registry[key]['label']}: {err}")

        for ini, spin in self.lanscope_spins.items():
            count = spin.value()
            if count <= 0:
                continue
            launched, err = launch_lanscope(ini, count, procs=self.spawned_procs)
            total += launched
            if err:
                errors.append(f"LANscope {ini}: {err}")

        if total == 0 and not errors:
            self.status.setText("Nothing selected.")
            self.status.setStyleSheet("color: %s;" % JOBY["red"])
            return

        msg = f"Launched {total} window(s) as 2.1{variant}."
        self.status.setText(msg)
        self.status.setStyleSheet("color: %s;" % JOBY["green"])
        if errors:
            QtWidgets.QMessageBox.warning(
                self, "Launcher — some tools failed",
                msg + "\n\nProblems:\n- " + "\n- ".join(errors))


def _qss_url(path):
    """Format an absolute path for use inside a QSS url(). Forward slashes
    work in Qt style sheets on every OS including Windows; quoting handles
    spaces in the path.
    """
    return '"%s"' % path.replace(os.sep, "/")


def _apply_joby_theme(app):
    """Apply the Joby brand look: off-white base, Joby-blue accents."""
    app.setStyle("Fusion")  # consistent, fully themeable across all OSes

    pal = QtGui.QPalette()
    pal.setColor(QtGui.QPalette.Window, QtGui.QColor(JOBY["off_white"]))
    pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor(JOBY["off_black"]))
    pal.setColor(QtGui.QPalette.Base, QtGui.QColor("#FFFFFF"))
    pal.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor(JOBY["off_white"]))
    pal.setColor(QtGui.QPalette.Text, QtGui.QColor(JOBY["off_black"]))
    pal.setColor(QtGui.QPalette.Button, QtGui.QColor(JOBY["off_white"]))
    pal.setColor(QtGui.QPalette.ButtonText, QtGui.QColor(JOBY["off_black"]))
    pal.setColor(QtGui.QPalette.Highlight, QtGui.QColor(JOBY["blue"]))
    pal.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor("#FFFFFF"))
    pal.setColor(QtGui.QPalette.ToolTipBase, QtGui.QColor(JOBY["off_black"]))
    pal.setColor(QtGui.QPalette.ToolTipText, QtGui.QColor("#FFFFFF"))
    app.setPalette(pal)

    app.setStyleSheet("""
        QWidget {{ background: {off_white}; color: {off_black}; }}
        QLabel {{ background: transparent; }}
        QToolTip {{ background: {off_black}; color: #FFFFFF; border: 0px; }}
        QScrollArea {{ border: 0px; }}
        QSpinBox {{
            background: #FFFFFF; color: {off_black};
            border: 1px solid {gray}; border-radius: 4px;
            padding: 2px 2px 2px 6px;
        }}
        QSpinBox:focus {{ border: 1px solid {blue}; }}
        QSpinBox:disabled {{ background: #ECECDD; color: #9AA3AB; }}
        QSpinBox::up-button, QSpinBox::down-button {{
            subcontrol-origin: border; width: 18px;
            background: {lightest_blue}; border-left: 1px solid {gray};
        }}
        QSpinBox::up-button {{
            subcontrol-position: top right;
            border-top-right-radius: 4px;
            border-bottom: 1px solid {gray};
        }}
        QSpinBox::down-button {{
            subcontrol-position: bottom right;
            border-bottom-right-radius: 4px;
        }}
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
            background: {light_blue};
        }}
        QSpinBox::up-button:pressed, QSpinBox::down-button:pressed {{
            background: {blue};
        }}
        QSpinBox::up-button:disabled, QSpinBox::down-button:disabled {{
            background: #ECECDD;
        }}
        QSpinBox::up-arrow {{
            image: url({spin_up}); width: 9px; height: 9px;
        }}
        QSpinBox::down-arrow {{
            image: url({spin_down}); width: 9px; height: 9px;
        }}
        QSpinBox::up-arrow:disabled, QSpinBox::down-arrow:disabled {{
            image: none;
        }}
        QPushButton {{
            background: #FFFFFF; color: {blue};
            border: 1px solid {gray}; border-radius: 6px;
            padding: 6px 14px; font-weight: 500;
        }}
        QPushButton:hover {{
            background: {lightest_blue}; border-color: {blue};
        }}
        QPushButton:disabled {{ color: #9AA3AB; border-color: #E2E2D5; }}
        QPushButton#LaunchButton {{
            background: {blue}; color: #FFFFFF; border: 0px; font-weight: 600;
        }}
        QPushButton#LaunchButton:hover {{ background: {orange}; }}
        QPushButton#VariantButton {{
            background: #FFFFFF; color: {blue};
            border: 2px solid {gray}; border-radius: 6px;
            padding: 0px;
        }}
        QPushButton#VariantButton:hover {{
            background: {lightest_blue}; border-color: {blue};
        }}
        QPushButton#VariantButton:checked {{
            background: {blue}; color: #FFFFFF; border: 2px solid {blue};
        }}
        QPushButton#VariantButton:checked:hover {{ background: {dark_blue}; }}
        QPlainTextEdit, QTreeWidget {{
            background: #FFFFFF; border: 1px solid {gray}; border-radius: 4px;
        }}
        QHeaderView::section {{
            background: {off_white}; color: {dark_blue_ui};
            border: 0px; border-bottom: 1px solid {gray};
            padding: 4px; font-weight: 600;
        }}
        QScrollBar:vertical {{
            background: #ECECDD; width: 12px; margin: 0px; border-radius: 6px;
        }}
        QScrollBar::handle:vertical {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {blue}, stop:1 {orange});
            border-radius: 5px; min-height: 36px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: transparent;
        }}
        QScrollBar:horizontal {{
            background: #ECECDD; height: 12px; margin: 0px; border-radius: 6px;
        }}
        QScrollBar::handle:horizontal {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 {blue}, stop:1 {orange});
            border-radius: 5px; min-width: 36px;
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0px;
        }}
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            background: transparent;
        }}
    """.format(
        spin_up=_qss_url(os.path.join(ASSETS_DIR, "spin_up.png")),
        spin_down=_qss_url(os.path.join(ASSETS_DIR, "spin_down.png")),
        **JOBY))


def qualification_gate():
    """Gate the launcher behind an operator-qualification confirmation.

    Returns True to proceed, False to abort (user is not qualified).
    """
    ask = QtWidgets.QMessageBox()
    ask.setWindowTitle("Operator qualification")
    ask.setIcon(QtWidgets.QMessageBox.Question)
    ask.setText("Are you appropriately qualified to operate inverter "
                "motor control tools?")
    ask.setStandardButtons(
        QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
    ask.setDefaultButton(QtWidgets.QMessageBox.No)
    if ask.exec_() == QtWidgets.QMessageBox.Yes:
        return True

    # Martin looks on while a 5-second self-destruct countdown runs.
    DenialDialog(seconds=5).exec_()
    return False


def main():
    # Honor the same high-DPI behavior the tools use.
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    app = QtWidgets.QApplication(sys.argv)
    _apply_joby_theme(app)

    icon_path = os.path.join(ASSETS_DIR, "joby_flight_test_logo.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QtGui.QIcon(icon_path))

    # Qualification gate — must pass before the launcher opens.
    if not qualification_gate():
        return

    win = LauncherWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
