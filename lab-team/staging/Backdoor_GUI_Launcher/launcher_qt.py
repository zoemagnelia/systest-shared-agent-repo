#!/usr/bin/env python3
"""
Inverter Control Launcher — SCITL2

QI inverters are displayed in a position-mirrored 6×2 matrix (QI number ×
A/B side). Control surfaces appear below in flat labelled rows.

Left-click  → launch  (button turns green while the process is open)
Right-click → close that specific window
Close All   → terminate every open window at once

Window placement uses a per-tool sequential slot system:
  • CG (Control GUI) windows fill a 2-column grid from the top of the screen.
  • PT (Parameter Tool) windows fill a 2-column strip below the CG area,
    always in the bottom half of the screen so they never overlap CG windows.
  • Each tool type tracks its own slot counter independently.
  • The row height used for each tool type adapts after the first real window
    of that type is measured, so subsequent slots shift to avoid overlap even
    when actual sizes differ from the initial estimates.

Requires `xdotool` (sudo apt install xdotool); positioning is silently
skipped when absent.
"""

import configparser
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

import yaml
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QSize
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QFrame,
    QTabWidget, QScrollArea, QMessageBox,
    QSizePolicy,
)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

TOOL_INI = {
    "cg": ("inverter_gui_{port}.ini",  "host"),
    "pt": ("last_settings_{port}.ini", "host1"),
}

_XDOTOOL = bool(shutil.which("xdotool"))
_WMCTRL  = bool(shutil.which("wmctrl"))   # preferred mover — handles decorators better

# ── Window size estimates ──────────────────────────────────────────────────────
# These seed the slot grid before any real window is measured.
# Set slightly LARGER than actual so reserved areas never overlap.
# After the first window of each type is placed, _measured_heights[tool_key]
# overrides these estimates for all subsequent slots.
_EST_MAIN_W = 600   # px — CG main window width
_EST_MAIN_H = 380   # px — CG main window height (conservative; updated on first measure)
_EST_COMP_W = 220   # px — CG companion window width
_EST_PT_W   = 900   # px — PT window width  (wide horizontal)
_EST_PT_H   = 300   # px — PT window height (updated on first measure)
_GAP        = 12    # px — gap between adjacent slot areas

# ── Per-tool slot registry ─────────────────────────────────────────────────────
# Two independent counters: CG and PT never share an index, and their slot
# positions live in completely different screen regions.
#
#   _slot_state["cg"]  → top area (fills downward from y=0)
#   _slot_state["pt"]  → bottom area (fills downward from y ≥ screen_h/2)
#
# Each state dict:  {"active": {slot_key: idx}, "free": [recycled idxs], "next": int}
_slot_state      = {
    "cg": {"active": {}, "free": [], "next": 0},
    "pt": {"active": {}, "free": [], "next": 0},
}
_slot_state_lock = threading.Lock()

# Measured actual window heights — updated after the first window of each type
# is detected and moved.  Using the actual height (≥ estimate) avoids the
# situation where row N + 1 slots start before row N windows actually end.
# We always take the MAX so tall outliers expand the row step for safety.
_measured_heights      = {}   # tool_key → int (pixels)
_measured_heights_lock = threading.Lock()

# Set of X11 window IDs already claimed by a placement thread.
# Prevents two concurrent threads from racing on the same window.
_placed_wids_global = set()
_placed_wids_lock   = threading.Lock()


# ── Design tokens ──────────────────────────────────────────────────────────────
_NAV_BG    = "#1E2D50"
_NAV_TEXT  = "#FFFFFF"
_NAV_BADGE = "#7B9CCF"
_CONTENT   = "#F0F3F8"
_CARD_BG   = "#FFFFFF"
_CARD_BDR  = "#D8E0ED"
_ACCENT    = "#2563EB"
_TEXT_PRI  = "#1E293B"
_TEXT_SEC  = "#64748B"
_RULE      = "#D8E0ED"
_ACTIVE_BG = "#16A34A"
_ACTIVE_BD = "#15803D"


# ── Application palette ────────────────────────────────────────────────────────

def _make_palette():
    p = QPalette()
    p.setColor(QPalette.Window,          QColor(_CONTENT))
    p.setColor(QPalette.WindowText,      QColor(_TEXT_PRI))
    p.setColor(QPalette.Base,            QColor(_CARD_BG))
    p.setColor(QPalette.AlternateBase,   QColor("#EAF0F8"))
    p.setColor(QPalette.ToolTipBase,     QColor(_CARD_BG))
    p.setColor(QPalette.ToolTipText,     QColor(_TEXT_PRI))
    p.setColor(QPalette.Text,            QColor(_TEXT_PRI))
    p.setColor(QPalette.Button,          QColor(_CARD_BG))
    p.setColor(QPalette.ButtonText,      QColor(_TEXT_PRI))
    p.setColor(QPalette.BrightText,      QColor("#000000"))
    p.setColor(QPalette.Highlight,       QColor(_ACCENT))
    p.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    p.setColor(QPalette.Link,            QColor(_ACCENT))
    p.setColor(QPalette.Mid,             QColor(_CARD_BDR))
    p.setColor(QPalette.Dark,            QColor("#8090A4"))
    p.setColor(QPalette.Shadow,          QColor("#8090A4"))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#9AAAB8"))
    p.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#9AAAB8"))
    p.setColor(QPalette.Disabled, QPalette.Text,       QColor("#9AAAB8"))
    return p


# ── Stylesheets ────────────────────────────────────────────────────────────────

_SS_BTN_OFF = (
    "QPushButton {"
    f" background-color: {_CARD_BG}; color: #374151;"
    f" border: 1px solid {_CARD_BDR}; border-radius: 5px;"
    " font-size: 8pt; padding: 3px 5px; min-width: 60px; min-height: 28px; }"
    "QPushButton:hover {"
    f" background-color: #EFF6FF; color: {_ACCENT}; border-color: {_ACCENT}; }}"
)

_SS_BTN_ON = (
    "QPushButton {"
    f" background-color: {_ACTIVE_BG}; color: #FFFFFF;"
    f" border: 1px solid {_ACTIVE_BD}; border-radius: 5px;"
    " font-size: 8pt; font-weight: bold; padding: 3px 5px;"
    " min-width: 60px; min-height: 28px; }"
    f"QPushButton:hover {{ background-color: {_ACTIVE_BD}; }}"
)

_SS_CLOSE_ALL = (
    "QPushButton { background-color: #DC2626; color: #FFFFFF; border: none;"
    " border-radius: 5px; padding: 4px 16px; font-size: 8pt; font-weight: bold; }"
    "QPushButton:hover { background-color: #B91C1C; }"
)

_SS_STATUS = (
    f"QStatusBar {{ background-color: {_CARD_BG}; color: {_TEXT_SEC};"
    f" border-top: 1px solid {_RULE}; font-size: 8pt; }}"
)

_SS_TABS = (
    f"QTabWidget::pane {{ border: none; background-color: {_CONTENT}; }}"
    "QTabBar::tab {"
    f" background: #E2EAF5; color: {_TEXT_SEC};"
    f" border: 1px solid {_CARD_BDR}; border-bottom: none;"
    " padding: 8px 0px; min-width: 145px;"
    " font-size: 9pt; margin-right: 2px;"
    " border-top-left-radius: 5px; border-top-right-radius: 5px; }"
    f"QTabBar::tab:selected {{ background: {_CONTENT}; color: {_ACCENT};"
    " font-weight: bold; }"
    f"QTabBar::tab:hover:!selected {{ background: #D0DCF0; color: {_TEXT_PRI}; }}"
)

_SS_APP = (
    "QScrollArea { border: none; background: transparent; }"
    "QScrollBar:vertical { background: #E8EFF8; width: 6px; margin: 0; }"
    "QScrollBar::handle:vertical { background: #B8C8DC; min-height: 20px;"
    " border-radius: 3px; }"
    "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
    "QScrollBar:horizontal { background: #E8EFF8; height: 6px; margin: 0; }"
    "QScrollBar::handle:horizontal { background: #B8C8DC; min-width: 20px;"
    " border-radius: 3px; }"
    "QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }"
)


# ── Slot registry helpers ──────────────────────────────────────────────────────

def _claim_slot(slot_key, tool_key):
    """
    Assign the next available index to slot_key within tool_key's registry.
    Returns the index.  Idempotent: re-claiming an active key returns the
    same index (handles rapid double-clicks).
    """
    with _slot_state_lock:
        state = _slot_state.get(tool_key) or _slot_state["cg"]
        if slot_key in state["active"]:
            return state["active"][slot_key]
        if state["free"]:
            state["free"].sort()
            idx = state["free"].pop(0)
        else:
            idx = state["next"]
            state["next"] += 1
        state["active"][slot_key] = idx
        return idx


def _release_slot(slot_key, tool_key):
    """Free slot_key's index so it can be reused."""
    with _slot_state_lock:
        state = _slot_state.get(tool_key) or _slot_state["cg"]
        idx = state["active"].pop(slot_key, None)
        if idx is not None:
            state["free"].append(idx)


def _release_all_slots():
    """Reset all registries (Close All button)."""
    with _slot_state_lock:
        for state in _slot_state.values():
            state["active"].clear()
            state["free"].clear()
            state["next"] = 0


def _record_measured_height(tool_key, h):
    """
    Update the measured height for tool_key if h is larger than what we
    have seen before.  Using the maximum ensures the row step is always
    conservative enough to prevent overlap.
    """
    with _measured_heights_lock:
        if h > _measured_heights.get(tool_key, 0):
            _measured_heights[tool_key] = h


# ── Slot position calculators ──────────────────────────────────────────────────

def _cg_area_bottom(screen_w, eff_cg_h):
    """
    Return the y-pixel immediately below the last occupied CG row.
    Used by _pt_slot_positions to anchor PT slots below CG.
    """
    with _slot_state_lock:
        active = dict(_slot_state["cg"]["active"])
    if not active:
        return 0
    pair_w        = _EST_MAIN_W + _GAP + _EST_COMP_W
    pairs_per_row = max(1, screen_w // max(pair_w + _GAP, 1))
    max_row       = max(active.values()) // pairs_per_row
    return (max_row + 1) * (eff_cg_h + _GAP)


def _cg_slot_positions(idx, screen_w):
    """
    (main_x, main_y, comp_x, comp_y) for CG slot index.

    Layout — 2 column-groups × rows, filling top-down:
        col 0                   col 1
        [main][comp]  gap  [main][comp]   ← row 0
        [main][comp]  gap  [main][comp]   ← row 1
        …

    Row height adapts to the tallest CG window seen so far so that
    earlier windows never extend into the next row's slot area.
    """
    with _measured_heights_lock:
        eff_h = max(_measured_heights.get("cg", 0), _EST_MAIN_H)
    pair_w        = _EST_MAIN_W + _GAP + _EST_COMP_W   # one [main+comp] unit
    row_step      = eff_h + _GAP
    pairs_per_row = max(1, screen_w // max(pair_w + _GAP, 1))
    col_step      = screen_w // pairs_per_row
    col           = idx % pairs_per_row
    row           = idx // pairs_per_row
    main_x        = col * col_step
    main_y        = row * row_step
    comp_x        = main_x + _EST_MAIN_W + _GAP
    comp_y        = main_y
    return main_x, main_y, comp_x, comp_y


def _pt_slot_positions(idx, screen_w, screen_h):
    """
    (main_x, main_y, comp_x, comp_y) for PT slot index.

    PT windows are wide and horizontal.  They are placed in a separate
    vertical band that is always in the LOWER half of the screen:

        pt_y_origin = max(CG area bottom + gap, screen_h / 2)

    This guarantees PT never overlaps CG windows as long as there are
    at most 2 rows of CG (the common case on a 1080 p display).
    If the screen is crowded, PT windows are clamped to the bottom edge.
    """
    with _measured_heights_lock:
        eff_pt_h = max(_measured_heights.get("pt", 0), _EST_PT_H)
        eff_cg_h = max(_measured_heights.get("cg", 0), _EST_MAIN_H)

    cg_bottom  = _cg_area_bottom(screen_w, eff_cg_h)
    # Always start at least halfway down so PT never overlaps top-row CG
    pt_y_origin = max(cg_bottom + _GAP, screen_h // 2)

    pair_w        = _EST_PT_W + _GAP
    row_step      = eff_pt_h + _GAP
    pairs_per_row = max(1, screen_w // max(pair_w + _GAP, 1))
    col_step      = screen_w // pairs_per_row
    col           = idx % pairs_per_row
    row           = idx // pairs_per_row
    pt_x          = col * col_step
    pt_y          = pt_y_origin + row * row_step
    # Clamp: keep top edge on screen so at least the window header is visible
    pt_y          = min(pt_y, max(0, screen_h - eff_pt_h))
    comp_x        = pt_x + _EST_PT_W + _GAP
    comp_y        = pt_y
    return pt_x, pt_y, comp_x, comp_y


def _slot_positions(idx, tool_key, screen_w, screen_h):
    """Dispatch to the correct position calculator for tool_key."""
    if tool_key == "pt":
        return _pt_slot_positions(idx, screen_w, screen_h)
    return _cg_slot_positions(idx, screen_w)


# ── Window-move helpers ────────────────────────────────────────────────────────

def _wmove(wid, x, y):
    """
    Move window `wid` so its top-left is at (x, y).

    1. xdotool windowactivate --sync  — lets the WM finish its own placement
       pass so our move wins.
    2. wmctrl (EWMH _NET_MOVERESIZE_WINDOW) — called twice; the first call
       may lose a compositor race, the second lands cleanly.
    3. Falls back to xdotool windowmove if wmctrl is absent.
    """
    if _XDOTOOL:
        subprocess.run(
            ["xdotool", "windowactivate", "--sync", wid],
            capture_output=True,
        )
    if _WMCTRL:
        wid_hex = hex(int(wid))
        subprocess.run(
            ["wmctrl", "-ir", wid_hex, "-b", "remove,maximized_vert,maximized_horz"],
            capture_output=True,
        )
        geo = f"0,{x},{y},-1,-1"
        subprocess.run(["wmctrl", "-ir", wid_hex, "-e", geo], capture_output=True)
        time.sleep(0.06)
        subprocess.run(["wmctrl", "-ir", wid_hex, "-e", geo], capture_output=True)
    elif _XDOTOOL:
        subprocess.run(
            ["xdotool", "windowmove", "--sync", wid, str(x), str(y)],
            capture_output=True,
        )


def _get_window_rect(wid):
    """Return (x, y, w, h) of window `wid` via xdotool, or None."""
    r = subprocess.run(
        ["xdotool", "getwindowgeometry", wid],
        capture_output=True, text=True,
    )
    pm = re.search(r"Position:\s*(\d+),(\d+)", r.stdout)
    gm = re.search(r"Geometry:\s*(\d+)x(\d+)", r.stdout)
    if pm and gm:
        return (int(pm.group(1)), int(pm.group(2)),
                int(gm.group(1)), int(gm.group(2)))
    return None


def _snapshot_windows():
    """Return the set of currently visible window IDs (xdotool)."""
    r = subprocess.run(
        ["xdotool", "search", "--onlyvisible", "--name", "."],
        capture_output=True, text=True,
    )
    if r.returncode == 0 and r.stdout.strip():
        return set(r.stdout.strip().split())
    return set()


def _place_windows(before_wids, slot_idx, tool_key, screen_w, screen_h,
                   slot_key=None, timeout=8.0):
    """
    Background thread — polls every 150 ms for new windows and places them.

    Positions are computed INSIDE the poll loop (not once at thread start)
    so that by the time window N+1 appears, the measured height from window N
    is already available.  This makes row-step adaptive without any explicit
    coordination between concurrent launch threads.

    Window classification (by area, largest first):
      • First  → main    → placed at (main_x, main_y)
      • Others → companion → placed at (comp_x, comp_y)

    Race safety: windows are claimed in _placed_wids_global the instant they
    are detected so concurrent threads skip already-claimed IDs.
    """
    if not (_XDOTOOL or _WMCTRL):
        return

    deadline      = time.monotonic() + timeout
    placed_wids   = set()
    main_placed   = False
    comp_deadline = None

    while time.monotonic() < deadline:
        time.sleep(0.15)

        if main_placed and comp_deadline and time.monotonic() > comp_deadline:
            break

        with _placed_wids_lock:
            already = set(_placed_wids_global)
        new_wids = _snapshot_windows() - before_wids - placed_wids - already
        if not new_wids:
            continue

        windows = []
        for wid in new_wids:
            rect = _get_window_rect(wid)
            if rect:
                _, _, rw, rh = rect
                if rw * rh > 2000:
                    windows.append((wid, rw, rh))
        if not windows:
            continue

        # Claim all found windows immediately to block concurrent threads
        with _placed_wids_lock:
            for wid, _, _ in windows:
                _placed_wids_global.add(wid)
                placed_wids.add(wid)

        windows.sort(key=lambda t: t[1] * t[2], reverse=True)

        for wid, w, h in windows:
            # Re-compute positions here (adaptive height may have changed)
            main_x, main_y, comp_x, comp_y = _slot_positions(
                slot_idx, tool_key, screen_w, screen_h
            )
            if not main_placed:
                tx = max(0, min(main_x, screen_w - w))
                ty = max(0, min(main_y, screen_h - h))
                _wmove(wid, tx, ty)
                main_placed   = True
                comp_deadline = time.monotonic() + 2.0
                # Update row-step for future slots of this tool type
                _record_measured_height(tool_key, h)
                print(f"[place] {tool_key} slot {slot_idx} main({slot_key}) "
                      f"→ ({tx},{ty}) {w}×{h}")
            else:
                tx = max(0, min(comp_x, screen_w - w))
                ty = max(0, min(comp_y, screen_h - h))
                _wmove(wid, tx, ty)
                print(f"[place] {tool_key} slot {slot_idx} comp({slot_key}) "
                      f"→ ({tx},{ty}) {w}×{h}")


# ── Shared widget helpers ──────────────────────────────────────────────────────

def _hline(color=_RULE):
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setFixedHeight(1)
    f.setStyleSheet(f"background-color: {color}; border: none;")
    return f


def _section_label(text):
    """Blue left-bar accent + bold label + thin rule."""
    outer = QWidget()
    outer.setStyleSheet("background: transparent;")
    v = QVBoxLayout(outer)
    v.setContentsMargins(0, 8, 0, 6)
    v.setSpacing(5)

    row = QHBoxLayout()
    row.setSpacing(8)
    row.setContentsMargins(0, 0, 0, 0)

    bar = QFrame()
    bar.setFixedWidth(3)
    bar.setFixedHeight(15)
    bar.setStyleSheet(
        f"background-color: {_ACCENT}; border: none; border-radius: 1px;"
    )

    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"color: {_TEXT_PRI}; font-size: 8pt; font-weight: bold;"
        " letter-spacing: 1px; background: transparent;"
    )

    row.addWidget(bar)
    row.addWidget(lbl)
    row.addStretch()
    v.addLayout(row)
    v.addWidget(_hline())
    return outer


def _parse_qi_grid(groups):
    """Split groups into QI dict and remaining list."""
    pat   = re.compile(r'^QI\s*(\d+)\s*([AB])$', re.IGNORECASE)
    qi    = {}
    other = []
    for g in groups:
        m = pat.match(g.get("label", "").strip())
        if m:
            qi[(int(m.group(1)), m.group(2).upper())] = g
        else:
            other.append(g)
    return qi, other


class RightClickButton(QPushButton):
    rightClicked = pyqtSignal()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.rightClicked.emit()
        else:
            super().mousePressEvent(event)


# ── Header bar ─────────────────────────────────────────────────────────────────

class HeaderBar(QWidget):
    """White application header with title and badge."""

    def __init__(self, station="SCITL2"):
        super().__init__()
        self.setFixedHeight(44)
        self.setAutoFillBackground(True)
        pal = self.palette()
        pal.setColor(QPalette.Window, QColor("#FFFFFF"))
        self.setPalette(pal)

        h = QHBoxLayout(self)
        h.setContentsMargins(16, 0, 16, 0)
        h.setSpacing(10)

        stripe = QFrame()
        stripe.setFixedSize(3, 20)
        stripe.setStyleSheet(
            f"background-color: {_ACCENT}; border: none; border-radius: 1px;"
        )

        title = QLabel(f"{station}  ·  Inverter Control")
        title.setStyleSheet(
            f"color: {_TEXT_PRI}; font-size: 11pt; font-weight: bold;"
            " background: transparent;"
        )

        badge = QLabel("LAB AUTOMATION")
        badge.setStyleSheet(
            f"color: {_TEXT_SEC}; font-size: 7pt; letter-spacing: 2px;"
            " background: transparent;"
        )

        h.addWidget(stripe)
        h.addSpacing(4)
        h.addWidget(title)
        h.addStretch()
        h.addWidget(badge)


# ── Core content widget (one per tool tab) ─────────────────────────────────────

class LauncherCore(QWidget):
    """
    Renders the QI 6×2 matrix and control-surface rows for a single tool.
    Window placement is handled by the global per-tool slot system.
    """
    status_message = pyqtSignal(str)

    def __init__(self, groups, tool_key, tool_dir):
        super().__init__()
        self.tool_key = tool_key
        self.tool_dir = tool_dir
        self.button_procs     = {}   # btn → [proc]
        self.button_slot_keys = {}   # btn → (slot_key, tool_key)

        ini_tmpl, host_key = TOOL_INI[tool_key]
        self.ini_tmpl = ini_tmpl
        self.host_key = host_key

        self._build(groups)

    # ── Layout ─────────────────────────────────────────────────────────────────

    def _build(self, groups):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(0)

        qi_grid, surfaces = _parse_qi_grid(groups)

        if qi_grid:
            root.addWidget(_section_label("QUAD INVERTERS"))
            root.addSpacing(8)
            root.addLayout(self._qi_matrix(qi_grid))

        if surfaces:
            root.addSpacing(8)
            # "CONTROL SURFACES" only when QI inverters are also present;
            # otherwise this is the only section so give it a generic header.
            surf_hdr = "CONTROL SURFACES" if qi_grid else "INVERTER SYSTEMS"
            root.addWidget(_section_label(surf_hdr))
            root.addSpacing(8)
            for group in surfaces:
                root.addLayout(self._surface_row(group))
                root.addSpacing(5)

        root.addStretch()

    # ── QI matrix ──────────────────────────────────────────────────────────────

    def _qi_matrix(self, qi_grid):
        numbers = sorted({k[0] for k in qi_grid})
        outer   = QGridLayout()
        outer.setHorizontalSpacing(10)
        outer.setVerticalSpacing(10)

        for ci, num in enumerate(numbers):
            hdr = QLabel(f"QI {num}")
            hdr.setAlignment(Qt.AlignCenter)
            hdr.setStyleSheet(
                f"color: {_ACCENT}; font-size: 9pt; font-weight: bold;"
                " background: transparent;"
            )
            outer.addWidget(hdr, 0, ci + 1)

        for ri, side in enumerate(["A", "B"]):
            side_lbl = QLabel(f"Side {side}")
            side_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            side_lbl.setStyleSheet(
                f"color: {_TEXT_SEC}; font-size: 8pt; background: transparent;"
            )
            outer.addWidget(side_lbl, ri + 1, 0)

            for ci, num in enumerate(numbers):
                group = qi_grid.get((num, side))
                outer.addWidget(
                    self._qi_cell(group) if group else QWidget(),
                    ri + 1, ci + 1,
                )

        return outer

    def _qi_cell(self, group):
        """White card with blue top-accent border and 2×2 button grid."""
        frame = QFrame()
        frame.setObjectName("qi_cell")
        frame.setStyleSheet(
            "QFrame#qi_cell {"
            f" border: 1px solid {_CARD_BDR};"
            f" border-top: 3px solid {_ACCENT};"
            " border-radius: 6px;"
            f" background-color: {_CARD_BG};"
            "}"
        )

        v = QVBoxLayout(frame)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(3)

        raw   = group.get("label", "")
        m     = re.match(r'QI\s*(\d+\s*[AB])', raw, re.IGNORECASE)
        short = m.group(1).replace(" ", "") if m else raw

        cell_lbl = QLabel(short)
        cell_lbl.setAlignment(Qt.AlignCenter)
        cell_lbl.setStyleSheet(
            f"border: none; background: transparent;"
            f" color: {_ACCENT}; font-size: 8pt; font-weight: bold;"
        )
        v.addWidget(cell_lbl)

        btn_grid = QGridLayout()
        btn_grid.setSpacing(3)
        for i, button in enumerate(group.get("buttons", [])[:4]):
            btn_grid.addWidget(self._make_btn(button, group), i // 2, i % 2)
        v.addLayout(btn_grid)

        return frame

    # ── Control surface row ────────────────────────────────────────────────────

    def _surface_row(self, group):
        row = QHBoxLayout()
        row.setSpacing(6)

        lbl = QLabel(group["label"])
        lbl.setFixedWidth(100)
        lbl.setStyleSheet(
            f"color: {_TEXT_PRI}; font-size: 8pt; background: transparent;"
        )
        row.addWidget(lbl)

        for button in group.get("buttons", []):
            row.addWidget(self._make_btn(button, group))
        row.addStretch()
        return row

    # ── Button factory ─────────────────────────────────────────────────────────

    def _make_btn(self, button, group):
        group_ip  = group.get("ip", "")
        group_lbl = group["label"]
        btn_lbl   = button["label"]
        script    = button["script"]
        port      = button.get("port")
        ip        = button.get("ip") or group_ip

        btn = RightClickButton(btn_lbl)
        btn.setStyleSheet(_SS_BTN_OFF)
        if ip:
            btn.setToolTip(f"{ip}  ·  port {port}" if port else ip)

        proc_ref = [None]
        slot_key = (group_lbl, btn_lbl)
        self.button_procs[btn]     = proc_ref
        self.button_slot_keys[btn] = (slot_key, self.tool_key)

        btn.clicked.connect(
            lambda _, s=script, l=btn_lbl, gl=group_lbl,
                       p=port, i=ip, b=btn, pr=proc_ref:
                self._launch(s, l, gl, p, i, b, pr)
        )
        btn.rightClicked.connect(
            lambda l=btn_lbl, gl=group_lbl, b=btn, pr=proc_ref:
                self._close_one(b, pr, l, gl)
        )
        return btn

    # ── INI ────────────────────────────────────────────────────────────────────

    def _write_ini(self, port, ip):
        path = os.path.join(self.tool_dir, self.ini_tmpl.format(port=port))
        cfg  = configparser.ConfigParser()
        if os.path.isfile(path):
            cfg.read(path)
        if "main" not in cfg:
            cfg["main"] = {}
        cfg["main"][self.host_key] = ip
        with open(path, "w") as fh:
            cfg.write(fh)

    # ── Process management ─────────────────────────────────────────────────────

    def _launch(self, script, label, group_label, port, ip, btn, proc_ref):
        if proc_ref[0] is not None and proc_ref[0].poll() is None:
            self.status_message.emit(f"{label} is already open.")
            return

        script_path = os.path.join(self.tool_dir, script)
        if not os.path.isfile(script_path):
            QMessageBox.critical(self, "Launcher", f"Script not found:\n{script_path}")
            return

        if port and ip:
            try:
                self._write_ini(port, ip)
            except OSError as e:
                QMessageBox.critical(self, "Launcher", f"Config write failed:\n{e}")
                return

        do_place = bool(_XDOTOOL or _WMCTRL)
        slot_key = (group_label, label)
        slot_idx = None

        if do_place:
            slot_idx = _claim_slot(slot_key, self.tool_key)

        try:
            before_wids = _snapshot_windows() if do_place else set()

            proc = subprocess.Popen(
                ["bash", script_path],
                cwd=self.tool_dir,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            proc_ref[0] = proc
            btn.setStyleSheet(_SS_BTN_ON)
            self.status_message.emit(
                f"Launched {label}" + (f"  →  {ip}" if ip else "")
            )
            print(f"Launched {label}: {script_path}" + (f" → {ip}" if ip else ""))

            if do_place:
                screen = QApplication.desktop().availableGeometry()
                threading.Thread(
                    target=_place_windows,
                    args=(before_wids, slot_idx, self.tool_key,
                          screen.width(), screen.height()),
                    kwargs={"slot_key": slot_key},
                    daemon=True,
                ).start()

        except OSError as e:
            if do_place and slot_idx is not None:
                _release_slot(slot_key, self.tool_key)
            QMessageBox.critical(self, "Launcher", f"Launch failed:\n{e}")

    def _close_one(self, btn, proc_ref, label, group_label=""):
        proc = proc_ref[0]
        if proc is None or proc.poll() is not None:
            self.status_message.emit(f"{label} is not open.")
            return
        pid = proc.pid
        try:
            os.killpg(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
        proc_ref[0] = None
        btn.setStyleSheet(_SS_BTN_OFF)
        self.status_message.emit(f"Closed {label}.")
        print(f"Closed {label} (pid {pid})")
        _release_slot((group_label, label), self.tool_key)

    def poll(self):
        for btn, proc_ref in self.button_procs.items():
            if proc_ref[0] is not None and proc_ref[0].poll() is not None:
                proc_ref[0] = None
                btn.setStyleSheet(_SS_BTN_OFF)
                sk, tk = self.button_slot_keys.get(btn, (None, None))
                if sk:
                    _release_slot(sk, tk)


# ── Main window ────────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self, groups, tool_dirs, station="SCITL2"):
        super().__init__()
        self.setWindowTitle(f"Inverter Control Launcher — {station}")
        self._cores  = []
        self._station = station

        screen = QApplication.desktop().availableGeometry()
        self.resize(
            min(1080, screen.width()  - 80),
            min(580,  screen.height() - 80),
        )

        self._build_ui(groups, tool_dirs)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(1000)

    def _build_ui(self, groups, tool_dirs):
        dual  = "pt" in tool_dirs
        tools = list(tool_dirs.keys())

        sb = self.statusBar()
        sb.showMessage("Ready")
        sb.setStyleSheet(_SS_STATUS)
        close_btn = QPushButton("Close All")
        close_btn.setStyleSheet(_SS_CLOSE_ALL)
        close_btn.clicked.connect(self._close_all)
        sb.addPermanentWidget(close_btn)

        central = QWidget()
        central.setStyleSheet(f"background-color: {_CONTENT};")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(HeaderBar(self._station))
        root.addWidget(_hline())

        if dual:
            tabs = QTabWidget()
            tabs.setStyleSheet(_SS_TABS)
            tabs.tabBar().setExpanding(False)
            for tool_key in tools:
                tab_label = "Control GUI" if tool_key == "cg" else "Parameter Tool"
                core = LauncherCore(groups, tool_key, tool_dirs[tool_key])
                core.status_message.connect(sb.showMessage)
                self._cores.append(core)
                scroll = QScrollArea()
                scroll.setWidget(core)
                scroll.setWidgetResizable(True)
                scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
                tabs.addTab(scroll, tab_label)
            root.addWidget(tabs)
        else:
            tool_key = tools[0]
            core = LauncherCore(groups, tool_key, tool_dirs[tool_key])
            core.status_message.connect(sb.showMessage)
            self._cores.append(core)
            scroll = QScrollArea()
            scroll.setWidget(core)
            scroll.setWidgetResizable(True)
            root.addWidget(scroll)

        self.setCentralWidget(central)

    def _close_all(self):
        closed = 0
        for core in self._cores:
            for btn, proc_ref in core.button_procs.items():
                proc = proc_ref[0]
                if proc is not None and proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                        closed += 1
                    except (ProcessLookupError, PermissionError):
                        pass
                    proc_ref[0] = None
                    btn.setStyleSheet(_SS_BTN_OFF)
        _release_all_slots()
        with _placed_wids_lock:
            _placed_wids_global.clear()
        self.statusBar().showMessage(
            f"Closed {closed} window(s)." if closed else "No open windows."
        )

    def _poll(self):
        for core in self._cores:
            core.poll()
        # Periodically prune stale window IDs so long sessions stay clean.
        self._poll_count = getattr(self, "_poll_count", 0) + 1
        if (_XDOTOOL or _WMCTRL) and self._poll_count % 15 == 0:
            visible = _snapshot_windows()
            with _placed_wids_lock:
                _placed_wids_global.intersection_update(visible)


# ── Entry point ────────────────────────────────────────────────────────────────

def load_config(path):
    with open(path) as fh:
        return yaml.safe_load(fh)


if __name__ == "__main__":
    config_path = (
        sys.argv[1] if len(sys.argv) > 1
        else os.path.join(SCRIPT_DIR, "scitl2_GUIlauncher_config.yaml")
    )
    config = load_config(config_path)

    cg_dir = os.path.expanduser(config["controlgui_dir"])
    if not os.path.isdir(cg_dir):
        sys.exit(f"ControlGUI directory not found: {cg_dir}")

    tool_dirs = {"cg": cg_dir}
    pt = config.get("parametertool_dir")
    if pt:
        pt_dir = os.path.expanduser(pt)
        if os.path.isdir(pt_dir):
            tool_dirs["pt"] = pt_dir

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(_make_palette())
    app.setStyleSheet(_SS_APP)

    station = config.get("station", "SCITL2")
    win = MainWindow(config.get("groups", []), tool_dirs, station)
    win.show()
    sys.exit(app.exec_())
