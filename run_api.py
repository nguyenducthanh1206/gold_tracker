"""Chay server API: python run_api.py  (mac dinh http://127.0.0.1:8000)"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from fxgold.api import create_app  # noqa: E402

if __name__ == "__main__":
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"),
                     port=int(os.environ.get("PORT", 8000)), debug=bool(os.environ.get("DEBUG")))
