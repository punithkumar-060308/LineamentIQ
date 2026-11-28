#!/usr/bin/env python3
"""Cross-platform one-command launcher for LineamentIQ (FastAPI + built React UI)."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def resolve_python() -> str:
    venv_win = ROOT / ".venv" / "Scripts" / "python.exe"
    venv_nix = ROOT / ".venv" / "bin" / "python"
    if venv_win.exists():
        return str(venv_win)
    if venv_nix.exists():
        return str(venv_nix)
    return sys.executable


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LineamentIQ full-stack application.")
    parser.add_argument("--demo", action="store_true", help="Open browser directly into Guided Demo Mode (?demo=true)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    dist_index = FRONTEND / "dist" / "index.html"
    if not dist_index.exists():
        print("[LineamentIQ] Building frontend production bundle...")
        npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
        subprocess.run([npm_cmd, "run", "build"], cwd=str(FRONTEND), check=True)

    py = resolve_python()
    url = f"http://127.0.0.1:{args.port}/" + ("?demo=true" if args.demo else "")
    print(f"[LineamentIQ] Starting server on {url} using {py}")

    proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", str(args.port)],
        cwd=str(BACKEND),
    )

    if not args.no_browser:
        time.sleep(2.5)
        webbrowser.open(url)

    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()


if __name__ == "__main__":
    main()
