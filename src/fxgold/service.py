"""Dieu phoi: thu thap -> lam sach -> luu CSDL."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from . import collector, processing
from .db import Database


def sync_online(db: Database, start: date, end: date | None = None) -> dict:
    """Cap nhat ty gia + vang tu API. Tra ve thong ke so dong ghi; loi tung nguon duoc bao rieng."""
    end = end or date.today()
    report = {"fx": 0, "gold": 0, "errors": []}
    usd_vnd = None
    try:
        raw = collector.fetch_fx(start, end)
        fx = processing.fx_to_vnd(raw)
        # USD/VND den tu Yahoo; cac ty gia cheo = ECB (Frankfurter) quy doi qua USD/VND cua Yahoo
        report["fx"] = (db.upsert_prices(fx[fx.asset_code == "USD"], "yahoo")
                        + db.upsert_prices(fx[fx.asset_code != "USD"], "frankfurter+yahoo"))
        usd_vnd = fx[fx.asset_code == "USD"].set_index("date")["value"]
    except Exception as e:  # noqa: BLE001
        report["errors"].append(f"Ty gia: {e}")
    try:
        gold = collector.fetch_gold(start, end)
        if usd_vnd is None:  # lay USD/VND da luu trong CSDL
            h = db.query(["USD"], start=str(start), end=str(end))
            usd_vnd = h.set_index("date")["value"] if not h.empty else pd.Series(dtype=float)
        g = processing.gold_to_vnd(gold, usd_vnd)
        usd_part, vnd_part = g[g.asset_code == "XAU_USD"], g[g.asset_code == "XAU_VND"]
        report["gold"] = db.upsert_prices(usd_part, "yahoo") + db.upsert_prices(vnd_part, "derived")
    except Exception as e:  # noqa: BLE001
        report["errors"].append(f"Vang: {e}")
    return report


def import_csv(db: Database, df: pd.DataFrame) -> int:
    """CSV can cot: asset_code, date, value."""
    need = {"asset_code", "date", "value"}
    if not need.issubset(df.columns):
        raise ValueError(f"CSV thieu cot: {need - set(df.columns)}")
    known = set(db.assets()["code"])
    df = df[df["asset_code"].isin(known)].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date", "value"])
    df = df[df["value"] > 0].drop_duplicates(["asset_code", "date"], keep="last")
    return db.upsert_prices(df, "csv")


def default_start(years: int = 2) -> date:
    return date.today() - timedelta(days=365 * years)
