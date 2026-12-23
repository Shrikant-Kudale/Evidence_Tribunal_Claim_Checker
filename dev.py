"""Start the API (port 8000) and the web app (port 5173) together:  python dev.py"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    npm = shutil.which("npm")
    if not npm:
        print("Node.js 20.19+ is required (npm not found).", file=sys.stderr)
        return 1
    if not (ROOT / "frontend" / "node_modules").is_dir():
        subprocess.run([npm, "ci"], cwd=ROOT / "frontend", check=True)
    processes = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--reload", "--port", "8000",
                          "--reload-dir", "src", "--reload-dir", "api"], cwd=ROOT),
        subprocess.Popen([npm, "run", "dev"], cwd=ROOT / "frontend"),
    ]
    print("Open http://localhost:5173  (Ctrl+C stops both)")
    try:
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in processes:
            if p.poll() is None:
                p.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
