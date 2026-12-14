#!/usr/bin/env python3
"""
IDONT PANEL CLI Wrapper
This script provides a simple entry point for the IDONT PANEL CLI.
"""

import os
import sys
from pathlib import Path

# Fast start: do not import the whole FastAPI app for CLI commands (see app/__init__.py).
os.environ.setdefault("IDONTPANEL_LIGHT_CLI", "1")

sys.path.insert(0, str(Path(__file__).parent))

try:
    from cli.main import app

    if len(sys.argv) == 1:
        sys.argv.append("--help")
    app(prog_name=os.environ.get("CLI_PROG_NAME", "idontpanel cli"))
except ImportError as e:
    print(f"Error importing CLI: {e}")
    print("Make sure you're running this from the IDONT PANEL project directory.")
    sys.exit(1)
except Exception as e:
    print(f"Error running CLI: {e}")
    sys.exit(1)
