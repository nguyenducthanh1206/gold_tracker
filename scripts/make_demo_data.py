"""Sinh DU LIEU GIA LAP (random walk) de chay thu ung dung khi khong co Internet.
KHONG phai du lieu that - nguon se duoc ghi la 'demo'. Dung: python scripts/make_demo_data.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fxgold.db import Database  # noqa: E402

BASE = {"USD": 25400, "EUR": 27500, "JPY": 170, "GBP": 32500, "CNY": 3500,
        "KRW": 18.5, "AUD": 16500, "SGD": 19000, "THB": 740, "XAU_USD": 2650}


def main(days: int = 730, seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=days, freq="D")
    db = Database("data/fxgold.db")
    for code, base in BASE.items():
        vol = 0.012 if code == "XAU_USD" else 0.003
        path = base * np.exp(np.cumsum(rng.normal(0.0002, vol, days)))
        df = pd.DataFrame({"asset_code": code, "date": idx, "value": path})
        db.upsert_prices(df, "demo")
    usd = db.query(["USD"]).set_index("date")["value"]
    gold = db.query(["XAU_USD"]).set_index("date")["value"]
    from fxgold.processing import TROY_OZ_PER_LUONG
    vnd = (gold * usd * TROY_OZ_PER_LUONG).dropna()
    db.upsert_prices(pd.DataFrame({"asset_code": "XAU_VND", "date": vnd.index, "value": vnd.values}), "demo")
    print("Da tao", db.count(), "dong demo trong data/fxgold.db")


if __name__ == "__main__":
    main()
