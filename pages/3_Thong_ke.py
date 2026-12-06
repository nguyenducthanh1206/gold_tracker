"""Thống kê: trung bình / cao nhất / thấp nhất; tăng giảm theo mốc thời gian và theo tháng, quý, năm."""
import pandas as pd
import streamlit as st

import backend
from components.common import (HORIZON_LABELS, PERIOD_COLS, fmt_ky, fmt_pct, fmt_price, fmt_signed,
                               require_data, run_backend, setup_page)
from components.filters import sidebar_filters

setup_page("Thống kê tăng / giảm", "📊")
require_data()

filters = sidebar_filters()
if not filters["codes"]:
    st.info("Hãy chọn ít nhất một mã ở thanh bên.")
    st.stop()

wide = run_backend(backend.get_wide, filters["codes"], filters["start"], filters["end"], default=None)
if wide is None or wide.empty:
    st.info("Không có dữ liệu trong khoảng ngày đã chọn.")
    st.stop()

# ---- 1. Thống kê trong khoảng ngày đã chọn
st.subheader("Thống kê trong khoảng ngày đã chọn")
pc = backend.period_change(wide)
if pc.empty:
    st.info("Chưa đủ dữ liệu (cần ít nhất 2 ngày).")
else:
    table = pc.assign(
        **{c: pc[c].map(fmt_price) for c in ["Gia dau ky", "Gia cuoi ky", "Cao nhat", "Thap nhat", "Trung binh"]},
        **{"Thay doi": pc["Thay doi"].map(fmt_signed), "Thay doi (%)": pc["Thay doi (%)"].map(fmt_pct),
           "Ngay cao nhat": pc["Ngay cao nhat"].map(lambda d: f"{d:%d/%m/%Y}"),
           "Ngay thap nhat": pc["Ngay thap nhat"].map(lambda d: f"{d:%d/%m/%Y}")},
    ).rename(columns=PERIOD_COLS)
    st.dataframe(table, hide_index=True)

# ---- 2. Thay đổi theo các mốc gần đây
st.subheader("Thay đổi so với các mốc gần đây (tính đến ngày cuối của dữ liệu)")
horizons = backend.multi_horizon(wide)
rows = []
for code, h in horizons.items():
    row = {"Mã": code}
    for _, r in h.iterrows():
        row[HORIZON_LABELS.get(r["Giai doan"], r["Giai doan"])] = fmt_pct(r["Thay doi (%)"])
    rows.append(row)
st.dataframe(pd.DataFrame(rows).fillna("—"), hide_index=True)
st.caption("Mốc nào dài hơn khoảng ngày đã chọn thì để trống hoặc bị cắt. Hãy mở rộng khoảng ngày để thấy đủ.")

# ---- 3. Tăng / giảm theo tháng, quý, năm
st.subheader("Mức tăng / giảm theo giai đoạn")
c1, c2 = st.columns(2)
freq_label = c1.selectbox("Giai đoạn", ["Tháng", "Quý", "Năm"])
code = c2.selectbox("Mã", list(wide.columns))
freq = {"Tháng": "month", "Quý": "quarter", "Năm": "year"}[freq_label]

changes = run_backend(backend.change_by_period, wide[code], freq, default=None)
if changes is None:
    st.stop()
changes = changes.dropna(subset=["Thay doi (%)"])
if changes.empty:
    st.info("Chưa đủ dữ liệu để so sánh giữa các giai đoạn. Hãy mở rộng khoảng ngày.")
    st.stop()

best = changes.loc[changes["Thay doi (%)"].idxmax()]
worst = changes.loc[changes["Thay doi (%)"].idxmin()]
m1, m2 = st.columns(2)
m1.metric(f"{freq_label} tăng mạnh nhất", fmt_pct(best["Thay doi (%)"]), fmt_ky(best["Ky"], freq), delta_color="off")
m2.metric(f"{freq_label} giảm mạnh nhất", fmt_pct(worst["Thay doi (%)"]), fmt_ky(worst["Ky"], freq), delta_color="off")

chart = changes.assign(Ky=changes["Ky"].map(lambda t: fmt_ky(t, freq, sortable=True))).set_index("Ky")
st.bar_chart(chart["Thay doi (%)"])
st.caption("Phần trăm thay đổi của giá cuối giai đoạn so với giá cuối giai đoạn liền trước. "
           "Giai đoạn đầu và cuối có thể chưa trọn vẹn nếu khoảng ngày đã chọn không bắt đầu / kết thúc đúng ranh giới.")

detail = changes.assign(
    Ky=changes["Ky"].map(lambda t: fmt_ky(t, freq)),
    **{"Dau ky": changes["Dau ky"].map(fmt_price), "Cuoi ky": changes["Cuoi ky"].map(fmt_price),
       "Thay doi (%)": changes["Thay doi (%)"].map(fmt_pct)},
).rename(columns={"Ky": freq_label, "Dau ky": "Giá đầu kỳ", "Cuoi ky": "Giá cuối kỳ", "Thay doi (%)": "Thay đổi (%)"})
st.dataframe(detail.iloc[::-1], hide_index=True)
