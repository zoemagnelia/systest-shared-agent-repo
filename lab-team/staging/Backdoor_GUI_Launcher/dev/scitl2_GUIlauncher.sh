#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/launcher_gui.py" "$SCRIPT_DIR/scitl2_GUIlauncher_config.yaml"
