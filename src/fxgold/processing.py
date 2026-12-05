"""Lam sach, bien doi, chuan hoa du lieu truoc khi luu CSDL."""
from __future__ import annotations

import numpy as np
import pandas as pd

TROY_OZ_PER_LUONG = 37.5 / 31.1034768  # 1 luong = 37.5 g ; 1 troy oz = 31.1034768 g


def fx_to_vnd(raw: pd.DataFrame) -> pd.DataFrame:
    """Tu 'USD -> x' doi thanh 'VND cho 1 don vi' (long format: asset_code,date,value)."""
    if raw.empty:
        return pd.DataFrame(columns=["asset_code", "date", "value"])
    wide = raw.pivot_table(index="date", columns="currency", values="usd_to", aggfunc="last")
    wide.index = pd.to_datetime(wide.index)
    wide = wide.sort_index().ffill()  # nguon VND (Yahoo) va ty gia cheo (ECB) lech ngay nghi
    if "VND" not in wide.columns:
        raise ValueError("Thieu cot VND de quy doi")
    out = pd.DataFrame(index=wide.index)
    out["USD"] = wide["VND"]
    for cur in wide.columns:
        if cur != "VND":
            out[cur] = wide["VND"] / wide[cur]      # VND/USD chia cur/USD = VND/cur
    return _melt(out)


def gold_to_vnd(gold: pd.DataFrame, usd_vnd: pd.Series) -> pd.DataFrame:
    """Tinh vang the gioi quy doi VND/luong = XAU_USD * USD/VND * (37.5/31.1035)."""
    g = clean_series(gold.set_index("date")["xau_usd"])
    usd = usd_vnd.copy(); usd.index = pd.to_datetime(usd.index)
    idx = g.index.union(usd.index)
    g, usd = g.reindex(idx).ffill(), usd.reindex(idx).ffill()
    vnd = (g * usd * TROY_OZ_PER_LUONG).dropna()
    usd_part = _melt(pd.DataFrame({"XAU_USD": g.dropna()}))
    vnd_part = _melt(pd.DataFrame({"XAU_VND": vnd}))
    return pd.concat([usd_part, vnd_part], ignore_index=True)


def clean_series(s: pd.Series) -> pd.Series:
    """Bo NaN/gia tri <=0, bo trung ngay, sap xep, loai ngoai lai cuc doan (>5x trung vi)."""
    s = pd.to_numeric(s, errors="coerce")
    s.index = pd.to_datetime(s.index)
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s = s[(s > 0) & s.notna()]
    if len(s) >= 5:
        med = s.median()
        s = s[(s < 5 * med) & (s > med / 5)]
    return s


def fill_calendar_days(wide: pd.DataFrame) -> pd.DataFrame:
    """Dien khuyet cuoi tuan/ngay le bang gia ngay lam viec gan nhat (forward fill)."""
    if wide.empty:
        return wide
    full = pd.date_range(wide.index.min(), wide.index.max(), freq="D")
    return wide.reindex(full).ffill()


def _melt(wide: pd.DataFrame) -> pd.DataFrame:
    wide = wide.copy(); wide.index.name = "date"
    long = wide.reset_index().melt(id_vars="date", var_name="asset_code", value_name="value")
    long = long.dropna(subset=["value"])
    long = long[np.isfinite(long["value"]) & (long["value"] > 0)]
    return long[["asset_code", "date", "value"]].reset_index(drop=True)


def to_wide(df: pd.DataFrame, fill: bool = True) -> pd.DataFrame:
    """Long (asset_code,date,value) -> wide (index=date, cot=asset_code)."""
    if df.empty:
        return pd.DataFrame()
    wide = df.pivot_table(index="date", columns="asset_code", values="value", aggfunc="last").sort_index()
    return fill_calendar_days(wide) if fill else wide
