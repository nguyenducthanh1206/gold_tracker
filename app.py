"""Trang chủ: Tổng quan giá vàng và tỷ giá mới nhất.

Chạy:  streamlit run app.py
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

import backend
from components.common import fmt_pct, fmt_price, require_data, run_backend, setup_page, sync_with_feedback

setup_page("Tổng quan")
require_data()

c1, c2, _ = st.columns([1.2, 1, 2])
years = c2.selectbox("Tải dữ liệu của", [1, 2], index=1, format_func=lambda y: f"{y} năm gần nhất")
if c1.button("🔄 Cập nhật từ API", type="primary", help="Cần Internet. Ghi đè giá của các ngày trùng."):
    sync_with_feedback(years)

latest = run_backend(backend.get_latest, default=pd.DataFrame())
if latest is None or latest.empty:
    st.info("Chưa có dữ liệu gần đây (trong 30 ngày cuối của CSDL).")
    st.stop()

st.caption(f"Giá mới nhất ngày {latest['date'].max():%d/%m/%Y}. "
           "Mức tăng/giảm so với phiên trước đó. Đơn vị ghi dưới mỗi thẻ: tỷ giá là VND cho 1 đơn vị ngoại tệ.")

for nhom, group in latest.groupby("nhom", sort=False):
    st.subheader(nhom)
    for start in range(0, len(group), 4):
        cols = st.columns(4)
        for col, (_, row) in zip(cols, group.iloc[start:start + 4].iterrows()):
            delta = None if pd.isna(row["change_pct"]) else fmt_pct(row["change_pct"])
            col.metric(row["code"], fmt_price(row["value"]), delta,
                       help=f"Ngày {row['date']:%d/%m/%Y}")
            col.caption(f"{row['ten']} · {row['don_vi']}")

with st.expander("Về nguồn dữ liệu"):
    st.markdown(
        "- **USD/VND:** Yahoo Finance (mã `VND=X`). **Ngoại tệ khác:** tỷ giá tham chiếu ECB (Frankfurter) "
        "quy đổi qua USD/VND.\n"
        "- **Vàng thế giới (XAU_USD):** Yahoo Finance (mã `GC=F`), đơn vị USD/oz.\n"
        "- **Vàng quy đổi (XAU_VND):** USD/oz × USD/VND × 37,5 / 31,1035, đơn vị VND/lượng. "
        "**Không phải giá SJC/DOJI niêm yết trong nước.**\n"
        "- Nguồn chỉ có ngày làm việc; khi vẽ biểu đồ, cuối tuần được điền bằng giá gần nhất.\n"
        "- Yahoo là endpoint không chính thức nên có thể thay đổi hoặc bị chặn.")

st.divider()
st.subheader("Diễn biến gần đây")
d1, d2 = st.columns(2)
code = d1.selectbox("Mã", latest["code"].tolist())
days = d2.radio("Khoảng thời gian", [30, 90, 180, 365, 0], index=1, horizontal=True,
                format_func=lambda d: "Tất cả" if d == 0 else f"{d} ngày")

end = latest["date"].max()
start_day = None if days == 0 else end - pd.Timedelta(days=days)
hist = run_backend(backend.get_history, [code], start_day, end, default=pd.DataFrame())
if hist is None or hist.empty:
    st.info("Không có dữ liệu trong khoảng này.")
else:
    series = hist.sort_values("date").set_index("date")["value"].rename(code)
    st.line_chart(series)
