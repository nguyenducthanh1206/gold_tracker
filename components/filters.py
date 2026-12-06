"""Bộ lọc dùng chung (thanh bên): nhóm, mã vàng / ngoại tệ, khoảng ngày."""
from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

import backend

DEFAULT_CODES = ("XAU_VND", "USD", "EUR")


def sidebar_filters(default_days: int = 365) -> dict:
    """Vẽ bộ lọc ở thanh bên, trả về dict: codes, start, end."""
    st.sidebar.header("Bộ lọc")
    assets = backend.get_assets()
    rng = backend.get_date_range()
    if assets.empty or rng is None:
        st.info("Chưa có dữ liệu.")
        st.stop()

    nhom_all = list(assets["nhom"].drop_duplicates())
    nhom = st.sidebar.multiselect("Nhóm", nhom_all, default=nhom_all)
    options = assets[assets["nhom"].isin(nhom)]
    labels = dict(zip(options["code"], options["nhan"]))
    default = [c for c in DEFAULT_CODES if c in labels] or list(labels)[:3]
    codes = st.sidebar.multiselect("Mã vàng / ngoại tệ", list(labels), default=default,
                                   format_func=labels.get)

    dmin, dmax = rng
    start_default = max(dmin, dmax - timedelta(days=default_days))
    picked = st.sidebar.date_input("Khoảng ngày", value=(start_default, dmax), min_value=dmin, max_value=dmax)
    if isinstance(picked, (tuple, list)):
        if len(picked) != 2:  # người dùng mới chọn ngày bắt đầu
            st.sidebar.info("Chọn tiếp ngày kết thúc.")
            st.stop()
        start, end = picked
    else:
        start = end = picked
    return {"codes": codes, "start": start, "end": end}


def load_history(filters: dict, **extra) -> pd.DataFrame:
    """Lấy lịch sử giá theo bộ lọc. Lỗi backend thì báo trên giao diện và trả về bảng rỗng."""
    try:
        return backend.get_history(filters["codes"], filters["start"], filters["end"], **extra)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Lỗi khi lấy dữ liệu: {exc}")
        return backend.get_history([])
