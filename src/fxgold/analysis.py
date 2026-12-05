"""Thong ke va chi so phan tich."""
from __future__ import annotations

import numpy as np
import pandas as pd


def period_change(wide: pd.DataFrame) -> pd.DataFrame:
    """Gia dau/cuoi ky, muc tang giam tuyet doi va %, cao/thap nhat, trung binh."""
    rows = []
    for c in wide.columns:
        s = wide[c].dropna()
        if len(s) < 2:
            continue
        first, last = s.iloc[0], s.iloc[-1]
        rows.append({
            "Ma": c, "Gia dau ky": first, "Gia cuoi ky": last,
            "Thay doi": last - first, "Thay doi (%)": (last / first - 1) * 100,
            "Cao nhat": s.max(), "Ngay cao nhat": s.idxmax().date(),
            "Thap nhat": s.min(), "Ngay thap nhat": s.idxmin().date(),
            "Trung binh": s.mean(),
        })
    return pd.DataFrame(rows)


def rebase(wide: pd.DataFrame, base: float = 100.0) -> pd.DataFrame:
    """Chuan hoa ve cung chi so 100 tai ngay dau de so sanh nhieu loai."""
    first = wide.apply(lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan)
    return wide.div(first) * base


def daily_returns(wide: pd.DataFrame) -> pd.DataFrame:
    return wide.pct_change(fill_method=None).dropna(how="all") * 100


def volatility(wide: pd.DataFrame, annualize: bool = True) -> pd.Series:
    r = daily_returns(wide)
    v = r.std()
    return v * np.sqrt(365) if annualize else v


def correlation(wide: pd.DataFrame) -> pd.DataFrame:
    return daily_returns(wide).corr()


def moving_averages(s: pd.Series, windows=(7, 30)) -> pd.DataFrame:
    out = pd.DataFrame({"Gia": s})
    for w in windows:
        out[f"MA{w}"] = s.rolling(w, min_periods=1).mean()
    return out


def change_by_period(s: pd.Series, freq: str = "ME") -> pd.DataFrame:
    """Muc tang/giam % theo thang ('ME'), quy ('QE') hoac nam ('YE')."""
    s = s.dropna()
    if s.empty:
        return pd.DataFrame(columns=["Ky", "Dau ky", "Cuoi ky", "Thay doi (%)"])
    g = s.resample(freq)
    first, last = g.first().dropna(), g.last().dropna()
    # lay gia cuoi ky truoc lam moc dau ky de khong mat bien dong giua cac ky
    prev_last = last.shift(1).fillna(first)
    df = pd.DataFrame({"Dau ky": prev_last, "Cuoi ky": last})
    df["Thay doi (%)"] = (df["Cuoi ky"] / df["Dau ky"] - 1) * 100
    df.index.name = "Ky"
    return df.reset_index()


def quick_ranges(end: pd.Timestamp) -> dict[str, pd.Timestamp]:
    return {
        "7 ngay": end - pd.Timedelta(days=7), "30 ngay": end - pd.Timedelta(days=30),
        "90 ngay": end - pd.Timedelta(days=90), "6 thang": end - pd.DateOffset(months=6),
        "1 nam": end - pd.DateOffset(years=1),
    }


def multi_horizon(s: pd.Series) -> pd.DataFrame:
    """% thay doi so voi cac moc 7/30/90 ngay, 6 thang, 1 nam truoc."""
    s = s.dropna()
    end = s.index.max(); rows = []
    for name, start in quick_ranges(end).items():
        sub = s[s.index >= start]
        if len(sub) >= 2:
            rows.append({"Giai doan": name, "Thay doi (%)": (sub.iloc[-1] / sub.iloc[0] - 1) * 100})
    return pd.DataFrame(rows)
