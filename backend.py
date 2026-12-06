"""CỔNG NỐI GIỮA GIAO DIỆN STREAMLIT VÀ BACKEND (package `fxgold` trong src/).

Giao diện (app.py, pages/, components/) chỉ gọi các hàm trong file này, không import trực tiếp fxgold.
Giao diện chạy cùng tiến trình với backend (import trực tiếp, không cần bật server Flask), dùng chung
CSDL SQLite với REST API: data/fxgold.db (đổi bằng biến môi trường FXGOLD_DB, giống run_api.py).

File này cũng là nơi đổi tên cột / thêm dấu tiếng Việt cho dữ liệu backend trả về (backend dùng tên
không dấu), để không phải sửa package fxgold.
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from fxgold import analysis, processing, service  # noqa: E402
from fxgold.db import Database  # noqa: E402

SEED_CSV = ROOT / "data" / "fxgold_prices.csv"

KIND_LABEL = {"gold": "Vàng", "currency": "Ngoại tệ"}
NAMES = {
    "USD": "Đô la Mỹ", "EUR": "Euro", "JPY": "Yên Nhật", "GBP": "Bảng Anh", "CNY": "Nhân dân tệ",
    "KRW": "Won Hàn Quốc", "AUD": "Đô la Úc", "SGD": "Đô la Singapore", "THB": "Baht Thái",
    "XAU_USD": "Vàng thế giới", "XAU_VND": "Vàng quy đổi",
}
FREQ = {"month": "ME", "quarter": "QE", "year": "YE"}


# ------------------------------------------------------------------ kết nối
@lru_cache(maxsize=1)
def get_db() -> Database:
    path = os.environ.get("FXGOLD_DB") or str(ROOT / "data" / "fxgold.db")
    return Database(path)


def _day(x) -> str | None:
    return None if x is None else pd.Timestamp(x).strftime("%Y-%m-%d")


def _decorate(df: pd.DataFrame, code_col: str, unit_col: str) -> pd.DataFrame:
    """Thêm tên tiếng Việt có dấu (ten) và đơn vị có dấu (don_vi)."""
    out = df.copy()
    out["ten"] = out[code_col].map(NAMES).fillna(out.get("name", out[code_col]))
    out["don_vi"] = out[unit_col].astype(str).str.replace("luong", "lượng", regex=False)
    return out


# ------------------------------------------------------------------ đọc
def record_count() -> int:
    return get_db().count()


def has_demo_data() -> bool:
    return not get_db().query(source="demo", limit=1).empty


def get_assets() -> pd.DataFrame:
    """Danh mục mã. Cột: code, name, kind, unit, ten, don_vi, nhom, nhan. Vàng xếp trước ngoại tệ."""
    df = get_db().assets().sort_values(["kind", "code"], ascending=[False, True]).reset_index(drop=True)
    df = _decorate(df, "code", "unit")
    df["nhom"] = df["kind"].map(KIND_LABEL).fillna(df["kind"])
    df["nhan"] = df["code"] + " · " + df["ten"]
    return df


def get_date_range():
    """(ngày đầu, ngày cuối) có dữ liệu, kiểu date; None nếu CSDL trống."""
    lo, hi = get_db().date_range()
    if lo is None:
        return None
    return date.fromisoformat(lo), date.fromisoformat(hi)


def get_sources() -> list[str]:
    rows = get_db().conn.execute("SELECT DISTINCT source FROM prices ORDER BY source").fetchall()
    return [r[0] for r in rows]


def get_history(codes=None, start=None, end=None, source=None, min_value=None, max_value=None) -> pd.DataFrame:
    """Lịch sử giá (mới nhất trước). Cột: id, asset_code, name, unit, date, value, source, note, ten, don_vi.
    codes là danh sách rỗng thì trả về bảng rỗng (khác với backend, nơi rỗng nghĩa là tất cả)."""
    if codes is not None and len(codes) == 0:
        df = get_db().query(["__none__"])
    else:
        df = get_db().query(list(codes) if codes else None, _day(start), _day(end), source,
                            min_value, max_value)
    if df.empty:
        return df.assign(ten=pd.Series(dtype=str), don_vi=pd.Series(dtype=str))
    return _decorate(df, "asset_code", "unit")


def get_latest() -> pd.DataFrame:
    """Giá mới nhất mỗi mã. Cột: code, ten, don_vi, nhom, date, value, change, change_pct
    (change là so với phiên trước đó; NaN nếu chưa có phiên trước)."""
    cols = ["code", "ten", "don_vi", "nhom", "date", "value", "change", "change_pct"]
    rng = get_date_range()
    if rng is None:
        return pd.DataFrame(columns=cols)
    df = get_db().query(None, start=str(rng[1] - timedelta(days=30)))
    assets = get_assets().set_index("code")
    rows = []
    for code, g in df.sort_values(["date", "id"]).groupby("asset_code", sort=False):
        last = g.iloc[-1]
        prev = g.iloc[-2] if len(g) > 1 else None
        change = float(last["value"] - prev["value"]) if prev is not None else float("nan")
        pct = change / float(prev["value"]) * 100 if prev is not None else float("nan")
        rows.append({"code": code, "date": last["date"], "value": float(last["value"]),
                     "change": change, "change_pct": pct})
    out = pd.DataFrame(rows, columns=["code", "date", "value", "change", "change_pct"])
    out = out.join(assets[["ten", "don_vi", "nhom"]], on="code")
    order = {c: i for i, c in enumerate(assets.index)}
    out = out.assign(_o=out["code"].map(order)).sort_values("_o").drop(columns="_o")
    return out[cols].reset_index(drop=True)


def get_wide(codes, start=None, end=None) -> pd.DataFrame:
    """Chuỗi giá theo ngày (đã điền cuối tuần bằng giá gần nhất): chỉ mục là ngày, mỗi cột là một mã."""
    df = get_history(codes, start, end)
    return processing.to_wide(df, fill=True) if not df.empty else pd.DataFrame()


# ------------------------------------------------------------------ thống kê (gọi package analysis)
def rebase(wide: pd.DataFrame) -> pd.DataFrame:
    return analysis.rebase(wide)


def period_change(wide: pd.DataFrame) -> pd.DataFrame:
    return analysis.period_change(wide)


def multi_horizon(wide: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {c: analysis.multi_horizon(wide[c]) for c in wide.columns}


def change_by_period(series: pd.Series, freq: str) -> pd.DataFrame:
    """freq: month | quarter | year."""
    return analysis.change_by_period(series, FREQ[freq])


def volatility(wide: pd.DataFrame) -> pd.Series:
    return analysis.volatility(wide)


def correlation(wide: pd.DataFrame) -> pd.DataFrame:
    return analysis.correlation(wide)


def moving_average(series: pd.Series, windows=(7, 30)) -> pd.DataFrame:
    return analysis.moving_averages(series.dropna(), windows)


# ------------------------------------------------------------------ ghi
def add_price(code: str, day, value: float, note: str = "") -> int:
    """Thêm một giá thủ công, trả về id. Báo ValueError (tiếng Việt) nếu không hợp lệ."""
    db = get_db()
    if code not in set(db.assets()["code"]):
        raise ValueError(f"Mã {code} không tồn tại.")
    if value is None or float(value) <= 0:
        raise ValueError("Giá phải lớn hơn 0.")
    d = _day(day)
    existing = db.query([code], d, d)
    if not existing.empty:
        raise ValueError(f"Đã có giá của {code} ngày {pd.Timestamp(d):%d/%m/%Y} "
                         f"(ID #{int(existing['id'].iloc[0])}). Hãy dùng tab Sửa.")
    db.add_price(code, d, float(value), "manual", note or "")
    return int(db.query([code], d, d)["id"].iloc[0])


def update_price(price_id: int, value=None, day=None, note=None) -> bool:
    if value is not None and float(value) <= 0:
        raise ValueError("Giá phải lớn hơn 0.")
    try:
        return get_db().update_price(int(price_id), value, _day(day), note)
    except ValueError as exc:
        raise ValueError("Không cập nhật được: ngày mới có thể đã có giá của mã này.") from exc


def delete_price(price_id: int) -> bool:
    return get_db().delete_price(int(price_id))


# ------------------------------------------------------------------ thu thập / nhập / xuất
def sync(years: int = 2) -> dict:
    """Tải tỷ giá + vàng từ API công khai (cần Internet). Trả về {fx, gold, errors[]}."""
    return service.sync_online(get_db(), service.default_start(years))


def import_csv(df: pd.DataFrame) -> int:
    """CSV cần cột asset_code, date, value. Trả về số dòng ghi được (mã lạ / giá <= 0 bị bỏ qua)."""
    return service.import_csv(get_db(), df)


def seed_from_csv(path: Path = SEED_CSV) -> int:
    """Nạp file CSV có sẵn của nhóm, giữ nguyên cột nguồn (source). Ghi đè các ngày trùng."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    need = {"asset_code", "date", "value"}
    if not need.issubset(df.columns):
        raise ValueError(f"File CSV thiếu cột: {sorted(need - set(df.columns))}")
    df = df[df["asset_code"].isin(set(get_db().assets()["code"]))].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date", "value"])
    df = df[df["value"] > 0].drop_duplicates(["asset_code", "date"], keep="last")
    if "source" not in df.columns:
        df["source"] = "csv"
    total = 0
    for src, part in df.groupby("source"):
        total += get_db().upsert_prices(part[["asset_code", "date", "value"]], str(src))
    return total


def export_csv_bytes(df: pd.DataFrame) -> bytes:
    """CSV UTF-8 có BOM, cùng định dạng với /api/export.csv (nhập lại được bằng import_csv)."""
    out = df.sort_values(["asset_code", "date"]).assign(date=lambda d: d["date"].dt.strftime("%Y-%m-%d"))
    return ("﻿" + out[["asset_code", "date", "value", "unit", "source"]].to_csv(index=False)).encode("utf-8")
