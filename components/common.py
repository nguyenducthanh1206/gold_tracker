"""Hàm dùng chung cho mọi trang: cấu hình trang, trạng thái CSDL trống, thông báo, định dạng số."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import backend

APP_NAME = "Theo dõi tỷ giá & giá vàng"

# Backend trả tên cột / nhãn không dấu; đổi sang có dấu để hiển thị.
PERIOD_COLS = {
    "Ma": "Mã", "Gia dau ky": "Giá đầu kỳ", "Gia cuoi ky": "Giá cuối kỳ", "Thay doi": "Thay đổi",
    "Thay doi (%)": "Thay đổi (%)", "Cao nhat": "Cao nhất", "Ngay cao nhat": "Ngày cao nhất",
    "Thap nhat": "Thấp nhất", "Ngay thap nhat": "Ngày thấp nhất", "Trung binh": "Trung bình",
}
HORIZON_LABELS = {"7 ngay": "7 ngày", "30 ngay": "30 ngày", "90 ngay": "90 ngày",
                  "6 thang": "6 tháng", "1 nam": "1 năm"}


def setup_page(title: str, icon: str = "🪙") -> None:
    """Gọi đầu tiên ở mỗi trang (set_page_config bắt buộc là lệnh Streamlit đầu tiên)."""
    st.set_page_config(page_title=f"{title} | {APP_NAME}", page_icon=icon, layout="wide")
    st.title(f"{icon} {title}")
    show_flash()
    if backend.has_demo_data():
        st.warning("Cơ sở dữ liệu đang chứa **dữ liệu giả lập** (nguồn `demo`, tạo bởi "
                   "scripts/make_demo_data.py). Không dùng số liệu này làm kết quả thật.")


def set_flash(message: str) -> None:
    """Lưu thông báo để hiện sau khi trang tự tải lại (st.rerun)."""
    st.session_state["_flash"] = message


def show_flash() -> None:
    if "_flash" in st.session_state:
        message = st.session_state["_flash"]
        del st.session_state["_flash"]
        st.success(message)


def run_backend(func, *args, default=None, **kwargs):
    """Gọi backend; nếu lỗi thì báo cho người dùng thay vì làm sập trang."""
    try:
        return func(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001 - muốn hiện mọi lỗi của backend lên giao diện
        st.error(f"Lỗi: {exc}")
        return default


def sync_with_feedback(years: int) -> bool:
    """Tải dữ liệu từ API và hiện kết quả. Trả về True nếu ghi được dòng nào."""
    with st.spinner("Đang tải dữ liệu từ Frankfurter (ECB) và Yahoo Finance..."):
        report = run_backend(backend.sync, years, default=None)
    if report is None:
        return False
    for err in report["errors"]:
        st.warning(f"Lỗi khi tải: {err}")
    wrote = report["fx"] + report["gold"]
    if wrote:
        st.success(f"Đã ghi {report['fx']} dòng tỷ giá và {report['gold']} dòng giá vàng.")
    elif not report["errors"]:
        st.info("Không có dữ liệu mới.")
    return wrote > 0


def require_data() -> None:
    """Nếu CSDL trống: hướng dẫn nạp dữ liệu rồi dừng trang."""
    if backend.record_count() > 0:
        return
    st.info("Cơ sở dữ liệu đang trống. Hãy nạp dữ liệu có sẵn của nhóm hoặc tải từ API để bắt đầu.")
    c1, c2 = st.columns(2)
    if backend.SEED_CSV.exists() and c1.button("📥 Nạp dữ liệu có sẵn (data/fxgold_prices.csv)", type="primary"):
        n = run_backend(backend.seed_from_csv, default=None)
        if n:
            set_flash(f"Đã nạp {n:,} dòng từ file CSV có sẵn.".replace(",", "."))
            st.rerun()
    if c2.button("🌐 Tải từ API (cần Internet)"):
        if sync_with_feedback(2):
            st.rerun()
    st.stop()


# ------------------------------------------------------------------ định dạng số kiểu Việt Nam
def fmt_price(x) -> str:
    """25400 -> '25.400,00'; 81103502.4 -> '81.103.502'; 168.88 -> '168,88'."""
    if x is None or pd.isna(x):
        return "—"
    s = f"{x:,.0f}" if abs(x) >= 100_000 else f"{x:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_signed(x) -> str:
    if x is None or pd.isna(x):
        return "—"
    sign = "+" if x > 0 else "-" if x < 0 else ""
    return f"{sign}{fmt_price(abs(x))}"


def fmt_pct(x) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{x:+.2f}".replace(".", ",") + "%"


def fmt_ky(ts, freq: str, sortable: bool = False) -> str:
    """Nhãn kỳ. sortable=True cho trục biểu đồ (YYYY-MM sắp đúng thứ tự), False để hiển thị trong bảng."""
    ts = pd.Timestamp(ts)
    if freq == "year":
        return f"{ts.year}"
    if freq == "quarter":
        q = (ts.month - 1) // 3 + 1
        return f"{ts.year}-Q{q}" if sortable else f"Q{q}/{ts.year}"
    return f"{ts.year}-{ts.month:02d}" if sortable else f"{ts.month:02d}/{ts.year}"
