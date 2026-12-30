"""Run all six offline VGPM-Bench verification scripts in order.

Usage:
    python3 -B scripts/verify_all.py          # regenerate all files under generated/
    python3 -B scripts/verify_all.py --check  # verify generated/ matches task-level data
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = [
    "first_round.py",
    "reuse.py",
    "maintenance.py",
    "sensitivity.py",
    "robustness.py",
    "tables.py",
]


def main():
    flags = ["--check"] if "--check" in sys.argv else []
    for name in SCRIPTS:
        cmd = [sys.executable, "-B", str(HERE / name), *flags]
        subprocess.run(cmd, check=True)
    mode = "verified" if flags else "rebuilt"
    print(f"All 6 VGPM-Bench stages {mode} successfully.")


if __name__ == "__main__":
    main()
