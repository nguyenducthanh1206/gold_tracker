"""Biểu đồ biến động theo thời gian, so sánh các mã, độ biến động và tương quan."""
import streamlit as st

import backend
from components.common import run_backend, setup_page, require_data
from components.filters import sidebar_filters

setup_page("Biểu đồ biến động", "📈")
require_data()

filters = sidebar_filters()
if not filters["codes"]:
    st.info("Hãy chọn ít nhất một mã ở thanh bên.")
    st.stop()

wide = run_backend(backend.get_wide, filters["codes"], filters["start"], filters["end"], default=None)
if wide is None or wide.empty:
    st.info("Không có dữ liệu trong khoảng ngày đã chọn.")
    st.stop()

tab_price, tab_risk = st.tabs(["Diễn biến giá", "Biến động & tương quan"])

with tab_price:
    single = wide.shape[1] == 1
    c1, c2 = st.columns(2)
    rebase = c1.checkbox("Chuẩn hóa về 100 tại đầu kỳ (để so sánh các mã có mức giá khác nhau)",
                         value=not single)
    show_ma = c2.checkbox("Hiện đường trung bình MA7 và MA30") if single else False

    st.subheader("Diễn biến giá theo thời gian")
    if show_ma:
        ma = backend.moving_average(wide[wide.columns[0]]).rename(columns={"Gia": "Giá"})
        st.line_chart(ma)
    elif rebase:
        st.line_chart(backend.rebase(wide))
        st.caption("Mỗi đường bắt đầu từ 100; trên 100 nghĩa là giá đã tăng so với đầu kỳ. "
                   "Cần chuẩn hóa vì vàng (hàng chục triệu VND) và ngoại tệ (vài chục đến vài chục nghìn VND) "
                   "khác nhau rất xa về mức giá.")
    else:
        st.line_chart(wide)
        if wide.shape[1] > 1:
            st.caption("Các mã có đơn vị và mức giá khác nhau nên đường nhỏ có thể bị dẹt; "
                       "hãy bật chuẩn hóa về 100 để so sánh.")

    st.subheader("So sánh mức thay đổi trong kỳ (%)")
    pc = backend.period_change(wide)
    if pc.empty:
        st.info("Chưa đủ dữ liệu (cần ít nhất 2 ngày).")
    else:
        st.bar_chart(pc.set_index("Ma")["Thay doi (%)"])
        st.caption("Phần trăm thay đổi từ đầu đến cuối khoảng ngày đã chọn.")

with tab_risk:
    st.subheader("Độ biến động năm hóa (%)")
    vol = backend.volatility(wide).dropna()
    if vol.empty:
        st.info("Chưa đủ dữ liệu để tính độ biến động.")
    else:
        st.bar_chart(vol)
        st.caption("Độ lệch chuẩn của lợi suất ngày, nhân căn 365. Càng cao thì giá càng dao động mạnh.")

    st.subheader("Tương quan lợi suất ngày")
    if wide.shape[1] < 2:
        st.info("Chọn từ 2 mã trở lên để xem tương quan.")
    else:
        corr = backend.correlation(wide).round(2)
        st.dataframe(corr)
        st.caption("Gần +1: hai mã thường cùng tăng/giảm. Gần -1: ngược chiều. Gần 0: ít liên quan.")
