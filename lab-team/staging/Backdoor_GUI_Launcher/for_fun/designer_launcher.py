#!/usr/bin/env python3
"""
MAISON INVERTER — Designer Mode
──────────────────────────────────────────────
Luxury interface for the scitl2 inverter control system.
Inspired by the quiet elegance of YSL, LV, and Gucci.

Left-click  → launch  (button fills gold)
Right-click → close that window
FERMER TOUT → close all
"""

import configparser
import os
import signal
import subprocess
import sys

import yaml
from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter, QPen, QColor
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton, QFrame,
    QScrollArea, QSizePolicy, QMessageBox, QSizeGrip,
)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

TOOL_INI = {
    "cg": ("inverter_gui_{port}.ini",  "host"),
    "pt": ("last_settings_{port}.ini", "host1"),
}

# ── Palette ────────────────────────────────────────────────────────────────────
BG       = "#080808"
PANEL    = "#0A0A0A"
SURFACE  = "#0E0E0E"
GOLD     = "#C4A75A"
GOLD_HI  = "#D9BF7A"
GOLD_DIM = "#3A3018"
GOLD_MID   = "#8A7240"
CREAM      = "#EDE8DC"
MUTED      = "#4A443C"
MUTED_LIT  = "#7A7060"   # readable version of muted for text on dark bg
RULE       = "#181510"

# ── Global stylesheet ──────────────────────────────────────────────────────────
GLOBAL_STYLE = f"""
QWidget     {{ background-color: {BG}; color: {CREAM}; border: none; }}
QScrollArea {{ border: none; background: transparent; }}

QScrollBar:vertical {{
    background: {PANEL};
    width: 5px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {GOLD_DIM};
    min-height: 24px;
    border-radius: 2px;
}}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{ height: 0; }}

QScrollBar:horizontal {{
    background: {PANEL};
    height: 5px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {GOLD_DIM};
    min-width: 24px;
    border-radius: 2px;
}}
QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {{ width: 0; }}
"""

# ── Button styles ──────────────────────────────────────────────────────────────
def _btn_off():
    return f"""
        QPushButton {{
            background-color: {SURFACE};
            color: {GOLD};
            border: 1px solid {GOLD_DIM};
            font-family: "Georgia", "DejaVu Serif", "Times New Roman", serif;
            font-size: 9pt;
            letter-spacing: 1px;
            padding: 5px 12px;
            min-width: 72px;
            min-height: 34px;
        }}
        QPushButton:hover {{
            background: qlineargradient(
                x1:0, y1:0, x2:0, y2:1,
                stop:0 #1A1710, stop:1 #0E0C08
            );
            border-color: {GOLD_MID};
            color: {GOLD_HI};
        }}
    """

def _btn_on():
    return f"""
        QPushButton {{
            background: qlineargradient(
                x1:0, y1:0, x2:0, y2:1,
                stop:0 {GOLD_HI}, stop:1 {GOLD}
            );
            color: {BG};
            border: 1px solid {GOLD_HI};
            font-family: "Georgia", "DejaVu Serif", "Times New Roman", serif;
            font-size: 9pt;
            letter-spacing: 1px;
            padding: 5px 12px;
            min-width: 72px;
            min-height: 34px;
            font-weight: bold;
        }}
        QPushButton:hover {{
            background: qlineargradient(
                x1:0, y1:0, x2:0, y2:1,
                stop:0 #EDD48A, stop:1 {GOLD_HI}
            );
            border-color: #EDD48A;
        }}
    """

def _action_btn_style():
    return f"""
        QPushButton {{
            background: transparent;
            color: {GOLD};
            border: 1px solid {GOLD_DIM};
            font-family: "Georgia", "DejaVu Serif", serif;
            font-size: 8pt;
            letter-spacing: 3px;
            padding: 4px 20px;
            min-height: 28px;
        }}
        QPushButton:hover {{
            border-color: {GOLD_MID};
            background: qlineargradient(
                x1:0, y1:0, x2:0, y2:1,
                stop:0 #181410, stop:1 #0C0A08
            );
            color: {GOLD_HI};
        }}
    """


# ── Decorative helpers ─────────────────────────────────────────────────────────

def _hline(color=RULE, height=1):
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setFixedHeight(height)
    f.setStyleSheet(f"background-color: {color}; border: none;")
    return f

def _ornament_sep():
    """A full-width  ──────── ◆ ────────  divider."""
    w = QWidget()
    w.setStyleSheet("background: transparent;")
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 4, 0, 4)
    h.setSpacing(12)

    for side in range(2):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFixedHeight(1)
        line.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        line.setStyleSheet(f"background-color: {GOLD}; border: none;")
        if side == 0:
            h.addWidget(line, 1)

    gem = QLabel("◆")
    gem.setStyleSheet(
        f"color: {GOLD}; font-size: 7pt; background: transparent; padding: 0;"
    )
    gem.setAlignment(Qt.AlignCenter)
    h.addWidget(gem)

    line2 = QFrame()
    line2.setFrameShape(QFrame.HLine)
    line2.setFixedHeight(1)
    line2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    line2.setStyleSheet(f"background-color: {GOLD}; border: none;")
    h.addWidget(line2, 1)

    return w

def _section_label(text):
    """  ✦  CONTROL GUI  ✦  style header label."""
    lbl = QLabel(f"✦  {text}  ✦")
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet(
        f"color: {GOLD}; font-family: 'Georgia', 'DejaVu Serif', serif;"
        f" font-size: 8pt; letter-spacing: 4px; background: transparent;"
    )
    return lbl


# ── Off-White rotating quotes ──────────────────────────────────────────────────
OW_QUOTES = [
    '"INVERTER"',
    '"HAUTE TENSION"',
    '"CONTROL"',
    '"BACKDOOR"',
    '"INDUSTRIAL"',
    '"PARAMETER"',
    '"SYSTEMS"',
    '"SCITL 2"',
    '"COLLECTION"',
    '"LAUNCHED"',
    '"DISCONNECTED"',
    '"FOR DISPLAY ONLY"',
]


class QuoteBar(QWidget):
    """Off-White style rotating quote strip."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(26)
        self.setStyleSheet(f"background-color: {PANEL};")
        self._idx = 0

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)

        self._lbl = QLabel(OW_QUOTES[0])
        self._lbl.setAlignment(Qt.AlignCenter)
        self._lbl.setStyleSheet(
            f"color: {MUTED_LIT};"
            f" font-family: 'Courier New', 'DejaVu Sans Mono', monospace;"
            f" font-size: 8pt;"
            f" letter-spacing: 5px;"
            f" background: transparent;"
        )
        h.addWidget(self._lbl)

    def next_quote(self):
        self._idx = (self._idx + 1) % len(OW_QUOTES)
        self._lbl.setText(OW_QUOTES[self._idx])


# ── Custom widgets ─────────────────────────────────────────────────────────────

class PatternWidget(QWidget):
    """
    Content background with an LV-style tiled monogram pattern.
    Tiles 'M I', '◆', and '✦' in a staggered brick grid at low opacity.
    """
    _TW = 88   # tile width
    _TH = 52   # tile height

    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {BG};")

        self._font_mono = QtGui.QFont("Georgia", 7)
        self._font_mono.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, 4)
        self._font_orn  = QtGui.QFont("Georgia", 6)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setOpacity(0.17)
        p.setPen(QColor(GOLD))

        tw, th = self._TW, self._TH
        w, h   = self.width(), self.height()

        # Rotate -12° around the widget centre for an LV-style diagonal repeat.
        # Tile far enough beyond the bounding box so no edge goes bare after rotation.
        p.save()
        p.translate(w / 2, h / 2)
        p.rotate(-12)
        half_diag = int((w * w + h * h) ** 0.5 / 2) + max(tw, th) * 2

        row = 0
        y   = -half_diag
        while y < half_diag + th:
            offset = (tw // 2) if (row % 2) else 0
            x   = -half_diag + offset
            col = 0
            while x < half_diag + tw:
                motif = col % 5
                if motif == 0:
                    p.setFont(self._font_mono)
                    p.drawText(x, y, "M I")
                elif motif == 1:
                    p.setFont(self._font_orn)
                    p.drawText(x, y, "◆")
                elif motif == 2:
                    p.setFont(self._font_orn)
                    p.drawText(x, y, "❋")
                elif motif == 3:
                    p.setFont(self._font_mono)
                    p.drawText(x, y, "M I")
                else:
                    p.setFont(self._font_orn)
                    p.drawText(x, y, "✦")
                x   += tw
                col += 1
            y   += th
            row += 1

        p.restore()
        p.end()


class AccentStripe(QWidget):
    """Gucci-style signature accent stripe — three-band crimson / void / emerald."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(3)
        self.setAttribute(Qt.WA_OpaquePaintEvent)

    def paintEvent(self, event):
        p = QPainter(self)
        w = self.width()
        third = w // 3
        p.fillRect(0,           0, third,          3, QColor("#5C0A0A"))
        p.fillRect(third,       0, third,          3, QColor("#181210"))
        p.fillRect(2 * third,   0, w - 2 * third,  3, QColor("#0A2C18"))
        p.end()


class InverterButton(QPushButton):
    """QPushButton that also fires rightClicked on right-mouse-press."""
    rightClicked = QtCore.pyqtSignal()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.rightClicked.emit()
        else:
            super().mousePressEvent(event)


class TitleBar(QWidget):
    """Frameless title bar — drag anywhere on it to move the parent window."""
    def __init__(self, parent_win):
        super().__init__()
        self._win  = parent_win
        self._drag = None
        self._build()

    def _build(self):
        self.setFixedHeight(118)
        self.setStyleSheet(f"background-color: {PANEL};")

        v = QVBoxLayout(self)
        v.setContentsMargins(24, 8, 24, 8)
        v.setSpacing(0)

        # ── Top row: corner stars + close ─────────────────────────────────────
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)

        star_l = QLabel("✦")
        star_l.setStyleSheet(
            f"color: {GOLD_DIM}; font-size: 9pt; background: transparent;"
        )

        close = QPushButton("✕")
        close.setFixedSize(26, 26)
        close.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {MUTED}; border: none; font-size: 11pt; }}
            QPushButton:hover {{ color: {GOLD}; }}
        """)
        close.clicked.connect(self._win.close)

        star_r = QLabel("✦")
        star_r.setStyleSheet(
            f"color: {GOLD_DIM}; font-size: 9pt; background: transparent;"
        )

        top.addWidget(star_l)
        top.addStretch()
        top.addWidget(star_r)
        top.addSpacing(8)
        top.addWidget(close)
        v.addLayout(top)

        # ── Main title ─────────────────────────────────────────────────────────
        title = QLabel("MAISON INVERTER")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(
            f"color: {GOLD};"
            f" font-family: 'Georgia', 'DejaVu Serif', serif;"
            f" font-size: 22pt;"
            f" letter-spacing: 10px;"
            f" background: transparent;"
        )
        v.addWidget(title)

        # ── Subtitle ───────────────────────────────────────────────────────────
        sub = QLabel("S C I T L 2   ·   H A U T E   T E N S I O N")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet(
            f"color: {MUTED_LIT};"
            f" font-family: 'Georgia', 'DejaVu Serif', serif;"
            f" font-size: 7pt;"
            f" letter-spacing: 5px;"
            f" background: transparent;"
        )
        v.addWidget(sub)

        # ── Ornamental rule with season ────────────────────────────────────────
        rule_row = QHBoxLayout()
        rule_row.setContentsMargins(40, 4, 40, 0)
        rule_row.setSpacing(10)

        for side in range(2):
            line = QFrame()
            line.setFrameShape(QFrame.HLine)
            line.setFixedHeight(1)
            line.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            line.setStyleSheet(f"background-color: {GOLD_DIM}; border: none;")
            if side == 0:
                rule_row.addWidget(line, 1)

        season = QLabel("SS 26")
        season.setStyleSheet(
            f"color: {MUTED}; font-family: 'Georgia', serif;"
            f" font-size: 6pt; letter-spacing: 3px; background: transparent;"
        )
        rule_row.addWidget(season)

        line2 = QFrame()
        line2.setFrameShape(QFrame.HLine)
        line2.setFixedHeight(1)
        line2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        line2.setStyleSheet(f"background-color: {GOLD_DIM}; border: none;")
        rule_row.addWidget(line2, 1)

        v.addLayout(rule_row)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos() - self._win.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag is not None:
            self._win.move(e.globalPos() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def paintEvent(self, event):
        """Large faint 'M I' watermark stamped behind the title text."""
        super().paintEvent(event)
        p = QPainter(self)
        p.setOpacity(0.045)
        p.setPen(QColor(GOLD))
        font = QtGui.QFont("Georgia", 68)
        font.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, 18)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, "M I")
        p.end()


class Footer(QWidget):
    def __init__(self, close_all_cb):
        super().__init__()
        self.setFixedHeight(48)
        self.setStyleSheet(f"background-color: {PANEL};")

        h = QHBoxLayout(self)
        h.setContentsMargins(24, 8, 24, 8)

        monogram = QLabel("M · I")
        monogram.setStyleSheet(
            f"color: {GOLD_DIM}; font-family: 'Georgia', serif;"
            f" font-size: 8pt; letter-spacing: 4px; background: transparent;"
        )

        serie = QLabel("SÉRIE LIMITÉE")
        serie.setStyleSheet(
            f"color: {MUTED}; font-family: 'Georgia', serif;"
            f" font-size: 6pt; letter-spacing: 4px; background: transparent;"
        )

        self.status = QLabel("")
        self.status.setStyleSheet(
            f"color: {MUTED}; font-family: 'Georgia', serif;"
            f" font-size: 8pt; letter-spacing: 2px; background: transparent;"
        )

        fermer = QPushButton("FERMER TOUT")
        fermer.setStyleSheet(_action_btn_style())
        fermer.clicked.connect(close_all_cb)

        h.addWidget(monogram)
        h.addSpacing(10)
        h.addWidget(serie)
        h.addSpacing(16)
        h.addWidget(self.status)
        h.addStretch()
        h.addWidget(fermer)


# ── Main window ────────────────────────────────────────────────────────────────

class DesignerLauncher(QWidget):
    def __init__(self, groups, tool_dirs):
        super().__init__()
        self.groups       = groups
        self.tool_dirs    = tool_dirs
        self.button_procs = {}

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setWindowTitle("Maison Inverter")
        self.setStyleSheet(GLOBAL_STYLE)

        screen  = QApplication.desktop().availableGeometry()
        self.resize(min(1350, screen.width() - 80), min(840, screen.height() - 80))

        self._footer    = Footer(self._close_all)
        self._quote_bar = QuoteBar()
        self._build_ui()

        self._grip = QSizeGrip(self)
        self._grip.setStyleSheet("QSizeGrip { background: transparent; }")
        self._grip.resize(self._grip.sizeHint())
        self._grip.raise_()

        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(1000)

        self._quote_timer = QtCore.QTimer(self)
        self._quote_timer.timeout.connect(self._quote_bar.next_quote)
        self._quote_timer.start(3500)

    def paintEvent(self, event):
        """1px gold border + corner bracket ornaments around the frameless window."""
        super().paintEvent(event)
        painter = QPainter(self)

        # Outer border
        pen = QPen(QColor(GOLD_DIM))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawRect(0, 0, self.width() - 1, self.height() - 1)

        # Corner bracket ornaments (L-shaped, gold)
        pen2 = QPen(QColor(GOLD))
        pen2.setWidth(1)
        painter.setPen(pen2)
        cs = 16   # arm length
        m  = 6    # margin from edge
        W, H = self.width() - 1, self.height() - 1
        # Top-left
        painter.drawLine(m,      m,      m + cs, m)
        painter.drawLine(m,      m,      m,      m + cs)
        # Top-right
        painter.drawLine(W - m,  m,      W - m - cs, m)
        painter.drawLine(W - m,  m,      W - m,      m + cs)
        # Bottom-left
        painter.drawLine(m,      H - m,  m + cs, H - m)
        painter.drawLine(m,      H - m,  m,      H - m - cs)
        # Bottom-right
        painter.drawLine(W - m,  H - m,  W - m - cs, H - m)
        painter.drawLine(W - m,  H - m,  W - m,      H - m - cs)

        painter.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_grip"):
            self._grip.move(
                self.width()  - self._grip.width()  - 2,
                self.height() - self._grip.height() - 2,
            )

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)   # leave room for the painted border
        root.setSpacing(0)

        root.addWidget(TitleBar(self))
        root.addWidget(_hline(GOLD_DIM))
        root.addWidget(AccentStripe())
        root.addWidget(self._quote_bar)
        root.addWidget(_hline(RULE))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        content = PatternWidget()
        scroll.setWidget(content)
        root.addWidget(scroll, stretch=1)

        root.addWidget(_hline(GOLD_DIM))
        root.addWidget(self._footer)

        self._populate_grid(content)

    def _populate_grid(self, parent):
        dual    = "pt" in self.tool_dirs
        tools   = list(self.tool_dirs.keys())
        max_col = max(len(g.get("buttons", [])) for g in self.groups)

        qi_rows      = [g for g in self.groups
                        if g.get("ip") and not any(b.get("ip") for b in g.get("buttons", []))]
        surface_rows = [g for g in self.groups if g not in qi_rows]

        grid = QGridLayout(parent)
        grid.setContentsMargins(32, 20, 32, 20)
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(6)

        GAP_COL = max_col + 1
        grid.setColumnMinimumWidth(GAP_COL, 28)

        row = 0

        if dual:
            for tool_idx, tool in enumerate(tools):
                text = "CONTROL GUI" if tool == "cg" else "PARAMETER TOOL"
                col  = 1 if tool == "cg" else GAP_COL + 1
                grid.addWidget(_section_label(text), row, col, 1, max_col, Qt.AlignCenter)
            row += 1
            grid.addWidget(_hline(GOLD_DIM), row, 0, 1, GAP_COL + max_col + 1)
            row += 1

        for group in qi_rows:
            self._add_row(grid, group, row, max_col, tools, GAP_COL)
            row += 1

        # Ornamental gold separator between QI and control surfaces
        sep_widget = _ornament_sep()
        grid.addWidget(sep_widget, row, 0, 1, GAP_COL + max_col + 1)
        row += 1

        for group in surface_rows:
            self._add_row(grid, group, row, max_col, tools, GAP_COL)
            row += 1

        grid.setRowStretch(row, 1)

    def _add_row(self, grid, group, row, max_col, tools, GAP_COL):
        group_ip = group.get("ip", "")

        lbl = QLabel(group["label"].upper())
        lbl.setStyleSheet(
            f"color: {CREAM}; font-family: 'Georgia', serif;"
            f" font-size: 9pt; letter-spacing: 2px; background: transparent;"
        )
        lbl.setMinimumWidth(110)
        grid.addWidget(lbl, row, 0, Qt.AlignVCenter)

        for col_offset, button in enumerate(group.get("buttons", [])):
            script = button["script"]
            port   = button.get("port")
            ip     = button.get("ip") or group_ip

            for tool in tools:
                grid_col     = (col_offset + 1) if tool == "cg" else (col_offset + GAP_COL + 1)
                tool_dir     = self.tool_dirs[tool]
                ini_tmpl, hk = TOOL_INI[tool]

                btn = InverterButton(button["label"].upper())
                btn.setStyleSheet(_btn_off())
                proc_ref = [None]
                self.button_procs[btn] = proc_ref

                btn.clicked.connect(
                    lambda _, s=script, l=button["label"], p=port, i=ip,
                               td=tool_dir, it=ini_tmpl, hk=hk, b=btn, pr=proc_ref:
                        self._launch(s, l, p, i, td, it, hk, b, pr)
                )
                btn.rightClicked.connect(
                    lambda l=button["label"], b=btn, pr=proc_ref:
                        self._close_one(b, pr, l)
                )
                grid.addWidget(btn, row, grid_col)

    # ── INI ───────────────────────────────────────────────────────────────────

    def _write_ini(self, tool_dir, port, ip, ini_tmpl, host_key):
        path = os.path.join(tool_dir, ini_tmpl.format(port=port))
        cfg  = configparser.ConfigParser()
        if os.path.isfile(path):
            cfg.read(path)
        if "main" not in cfg:
            cfg["main"] = {}
        cfg["main"][host_key] = ip
        with open(path, "w") as f:
            cfg.write(f)

    # ── Launch / close ────────────────────────────────────────────────────────

    def _launch(self, script, label, port, ip, tool_dir, ini_tmpl, host_key, btn, proc_ref):
        if proc_ref[0] is not None and proc_ref[0].poll() is None:
            self._footer.status.setText(f"{label.upper()}  ALREADY OPEN")
            return

        script_path = os.path.join(tool_dir, script)
        if not os.path.isfile(script_path):
            QMessageBox.critical(self, "Launcher", f"Script not found:\n{script_path}")
            return

        if port and ip:
            try:
                self._write_ini(tool_dir, port, ip, ini_tmpl, host_key)
            except OSError as e:
                QMessageBox.critical(self, "Launcher", f"Config write failed:\n{e}")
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
            btn.setStyleSheet(_btn_on())
            self._footer.status.setText(
                f"{label.upper()}  ·  {ip}" if ip else label.upper()
            )
            print(f"Launched {label}: {script_path}" + (f" → {ip}" if ip else ""))
        except OSError as e:
            QMessageBox.critical(self, "Launcher", f"Launch failed:\n{e}")

    def _close_one(self, btn, proc_ref, label):
        proc = proc_ref[0]
        if proc is None or proc.poll() is not None:
            self._footer.status.setText(f"{label.upper()}  NOT OPEN")
            return
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            print(f"Closed {label} (pid {proc.pid})")
        except (ProcessLookupError, PermissionError):
            pass
        proc_ref[0] = None
        btn.setStyleSheet(_btn_off())
        self._footer.status.setText(f"{label.upper()}  CLOSED")

    def _close_all(self):
        closed = 0
        for btn, proc_ref in self.button_procs.items():
            proc = proc_ref[0]
            if proc is not None and proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    closed += 1
                except (ProcessLookupError, PermissionError):
                    pass
                proc_ref[0] = None
                btn.setStyleSheet(_btn_off())
        self._footer.status.setText(
            f"{closed}  WINDOWS CLOSED" if closed else "NO OPEN WINDOWS"
        )

    def _poll(self):
        for btn, proc_ref in self.button_procs.items():
            proc = proc_ref[0]
            if proc is not None and proc.poll() is not None:
                proc_ref[0] = None
                btn.setStyleSheet(_btn_off())


# ── Entry point ────────────────────────────────────────────────────────────────

def load_config(path):
    with open(path) as f:
        return yaml.safe_load(f)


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
        pt = os.path.expanduser(pt)
        if os.path.isdir(pt):
            tool_dirs["pt"] = pt

    app = QApplication(sys.argv)
    win = DesignerLauncher(config.get("groups", []), tool_dirs)
    win.show()
    sys.exit(app.exec_())
