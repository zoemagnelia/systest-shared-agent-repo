#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/designer_launcher.py" "$SCRIPT_DIR/../scitl2/config.yaml"
