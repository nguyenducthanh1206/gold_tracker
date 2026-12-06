"""Quản lý dữ liệu: thêm, sửa, xóa bản ghi; nhập / xuất CSV. Xem, tìm kiếm, lọc nằm ở trang Tra cứu."""
import io
from datetime import date

import pandas as pd
import streamlit as st

import backend
from components.common import fmt_price, require_data, run_backend, set_flash, setup_page
from components.filters import load_history, sidebar_filters

setup_page("Quản lý dữ liệu", "🗂️")
require_data()

filters = sidebar_filters()
history = load_history(filters)
assets = backend.get_assets()
labels = dict(zip(assets["code"], assets["nhan"]))

tab_add, tab_edit, tab_del, tab_io = st.tabs(["➕ Thêm", "✏️ Sửa", "🗑️ Xóa", "📁 Nhập / xuất CSV"])

# ------------------------------------------------------------------ THÊM
with tab_add:
    st.caption("Đơn vị: USD, EUR, JPY... là VND cho 1 đơn vị ngoại tệ; XAU_USD là USD/oz; XAU_VND là VND/lượng. "
               "Mỗi mã chỉ có một giá cho mỗi ngày.")
    with st.form("form_add"):
        c1, c2 = st.columns(2)
        code = c1.selectbox("Mã", list(labels), format_func=labels.get)
        day = c2.date_input("Ngày", value=date.today())
        value = st.number_input("Giá", min_value=0.0, value=0.0, step=1.0, format="%.2f")
        note = st.text_input("Ghi chú (tuỳ chọn)", placeholder="Ví dụ: giá SJC tại cửa hàng")
        submitted = st.form_submit_button("Thêm bản ghi", type="primary")

    if submitted:
        new_id = None
        try:
            new_id = backend.add_price(code, day, value, note)
        except ValueError as exc:
            st.error(str(exc))
        if new_id is not None:
            set_flash(f"Đã thêm bản ghi #{new_id}: {code} ngày {day:%d/%m/%Y}.")
            st.rerun()

# ------------------------------------------------------------------ chọn bản ghi (dùng cho Sửa và Xóa)
candidates = history.head(200)  # history đã sắp xếp mới nhất trước
pick_labels = {int(r.id): f"#{r.id} · {r.date:%d/%m/%Y} · {r.asset_code} · {fmt_price(r.value)}"
               for r in candidates.itertuples()}
SYNC_NOTE = ("Lưu ý: bản ghi lấy từ API sẽ bị **ghi đè lại** (hoặc được tải lại nếu đã xóa) ở lần "
             "bấm \"Cập nhật từ API\" kế tiếp, vì dữ liệu API được ghi theo kiểu UPSERT. "
             "Bản ghi nhập thủ công (nguồn `manual`) thì không bị ảnh hưởng.")

# ------------------------------------------------------------------ SỬA
with tab_edit:
    if not pick_labels:
        st.info("Không có bản ghi nào theo bộ lọc ở thanh bên.")
    else:
        st.caption("Hiển thị tối đa 200 bản ghi mới nhất theo bộ lọc ở thanh bên. " + SYNC_NOTE)
        rid = st.selectbox("Chọn bản ghi cần sửa", list(pick_labels), format_func=pick_labels.get, key="edit_pick")
        rec = candidates[candidates["id"] == rid].iloc[0]
        st.write(f"Mã: **{rec['asset_code']}** · {rec['ten']} · {rec['don_vi']} · nguồn `{rec['source']}`")
        with st.form(f"form_edit_{rid}"):
            c1, c2 = st.columns(2)
            e_day = c1.date_input("Ngày", value=rec["date"].date())
            e_value = c2.number_input("Giá", min_value=0.0, value=float(rec["value"]), step=1.0, format="%.2f")
            e_note = st.text_input("Ghi chú", value=rec["note"] or "")
            saved = st.form_submit_button("Lưu thay đổi", type="primary")

        if saved:
            ok = False
            try:
                ok = backend.update_price(rid, value=e_value, day=e_day, note=e_note)
                if not ok:
                    st.error("Không tìm thấy bản ghi (có thể đã bị xóa).")
            except ValueError as exc:
                st.error(str(exc))
            if ok:
                set_flash(f"Đã cập nhật bản ghi #{rid}.")
                st.rerun()

# ------------------------------------------------------------------ XÓA
with tab_del:
    if not pick_labels:
        st.info("Không có bản ghi nào theo bộ lọc ở thanh bên.")
    else:
        st.caption("Hiển thị tối đa 200 bản ghi mới nhất theo bộ lọc ở thanh bên. " + SYNC_NOTE)
        del_id = st.selectbox("Chọn bản ghi cần xóa", list(pick_labels), format_func=pick_labels.get, key="del_pick")
        confirm = st.checkbox("Tôi chắc chắn muốn xóa bản ghi này (không hoàn tác được)")
        if st.button("Xóa bản ghi", disabled=not confirm):
            deleted = False
            try:
                deleted = backend.delete_price(del_id)
                if not deleted:
                    st.error("Không tìm thấy bản ghi (có thể đã bị xóa).")
            except Exception as exc:  # noqa: BLE001
                st.error(f"Không xóa được: {exc}")
            if deleted:
                set_flash(f"Đã xóa bản ghi #{del_id}.")
                st.rerun()

# ------------------------------------------------------------------ NHẬP / XUẤT
with tab_io:
    st.subheader("Xuất")
    everything = run_backend(backend.get_history, default=None)
    if everything is not None and not everything.empty:
        st.download_button(f"⬇️ Tải toàn bộ CSDL ({len(everything):,} dòng)".replace(",", "."),
                           backend.export_csv_bytes(everything), file_name="fxgold_prices.csv", mime="text/csv")

    st.subheader("Nhập từ file CSV")
    st.caption("File cần có cột `asset_code`, `date`, `value` (file xuất ở trên nhập lại được). "
               "Dòng có mã lạ hoặc giá không hợp lệ sẽ bị bỏ qua; ngày đã có giá sẽ bị ghi đè.")
    uploaded = st.file_uploader("Chọn file CSV", type="csv")
    if uploaded is not None and st.button("Nhập vào CSDL", type="primary"):
        message = None
        try:
            df = pd.read_csv(io.BytesIO(uploaded.getvalue()), encoding="utf-8-sig")
            n = backend.import_csv(df)
            skipped = len(df) - n
            message = f"Đã nhập {n} dòng" + (f", bỏ qua {skipped} dòng không hợp lệ." if skipped else ".")
        except Exception as exc:  # noqa: BLE001 - file hỏng, thiếu cột, sai định dạng...
            st.error(f"Không nhập được file: {exc}")
        if message:
            set_flash(message)
            st.rerun()  # đặt ngoài try để không bị except nuốt mất

    if backend.SEED_CSV.exists():
        st.subheader("Nạp lại dữ liệu có sẵn")
        st.caption("Nạp data/fxgold_prices.csv của nhóm. Ghi đè các ngày trùng, kể cả giá đã sửa tay.")
        if st.button("📥 Nạp lại từ data/fxgold_prices.csv"):
            n = run_backend(backend.seed_from_csv, default=None)
            if n:
                set_flash(f"Đã nạp {n} dòng.")
                st.rerun()
