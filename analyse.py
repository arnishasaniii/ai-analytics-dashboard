"""
Backwards-compatible entry point.

The app now lives in app.py. This shim keeps existing deployments that point
at analyse.py working; switch the Streamlit Cloud "main file" to app.py and
this file can be deleted.
"""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
