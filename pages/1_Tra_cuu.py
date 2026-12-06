"""Tra cứu lịch sử giá: lọc theo mã, ngày, nguồn, khoảng giá, từ khóa; tải về CSV."""
import streamlit as st

import backend
from components.common import fmt_price, require_data, setup_page
from components.filters import load_history, sidebar_filters

MAX_ROWS = 5000

setup_page("Tra cứu lịch sử giá", "🔎")
require_data()

filters = sidebar_filters()

c1, c2, c3, c4 = st.columns(4)
source = c1.selectbox("Nguồn", ["Tất cả"] + backend.get_sources())
vmin = c2.number_input("Giá từ (0 = không giới hạn)", min_value=0.0, value=0.0, step=1.0)
vmax = c3.number_input("Giá đến (0 = không giới hạn)", min_value=0.0, value=0.0, step=1.0)
keyword = c4.text_input("Từ khóa (mã, tên, ghi chú)")

df = load_history(filters, source=None if source == "Tất cả" else source,
                  min_value=vmin or None, max_value=vmax or None)

if keyword.strip() and not df.empty:
    kw = keyword.strip().lower()
    haystack = (df["asset_code"] + " " + df["ten"] + " " + df["name"] + " " + df["note"].fillna("")).str.lower()
    df = df[haystack.str.contains(kw, regex=False)]

if df.empty:
    st.info("Không có bản ghi nào. Hãy chọn ít nhất một mã ở thanh bên, hoặc nới bộ lọc.")
    st.stop()

caption = f"{len(df):,} bản ghi".replace(",", ".")
if len(df) > MAX_ROWS:
    caption += f" (bảng chỉ hiển thị {MAX_ROWS:,} dòng mới nhất, file tải về có đủ)".replace(",", ".")
st.caption(caption)

show = df.head(MAX_ROWS).assign(
    date=lambda d: d["date"].dt.strftime("%d/%m/%Y"),
    value=lambda d: d["value"].map(fmt_price),
    note=lambda d: d["note"].fillna(""),
)[["id", "asset_code", "ten", "date", "value", "don_vi", "source", "note"]].rename(columns={
    "id": "ID", "asset_code": "Mã", "ten": "Tên", "date": "Ngày", "value": "Giá",
    "don_vi": "Đơn vị", "source": "Nguồn", "note": "Ghi chú"})
st.dataframe(show, hide_index=True)

st.download_button("⬇️ Tải về CSV", backend.export_csv_bytes(df), file_name="lich_su_gia.csv", mime="text/csv")
