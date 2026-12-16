"""Run with a regular Python install, or the embedded Python found on this PC."""
import os
from pathlib import Path
import runpy
import secrets
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
if (ROOT / ".deps").exists():
    sys.path.insert(0, str(ROOT / ".deps"))
os.chdir(ROOT)
if __name__ == "__main__":
    (ROOT / "data").mkdir(exist_ok=True)
    password_file = ROOT / "data" / "host_password.txt"
    if not os.getenv("HOST_PASSWORD"):
        if not password_file.exists():
            password_file.write_text(secrets.token_urlsafe(18), encoding="utf-8")
        os.environ["HOST_PASSWORD"] = password_file.read_text(encoding="utf-8").strip()
        print("Host password: " + os.environ["HOST_PASSWORD"], flush=True)
    sys.argv = ["streamlit", "run", str(ROOT / "app.py"), *sys.argv[1:]]
    runpy.run_module("streamlit", run_name="__main__")
