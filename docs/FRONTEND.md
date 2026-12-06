# Giao diện Streamlit

Giao diện nằm cùng repo với backend và chạy cùng tiến trình: Streamlit import trực tiếp package `fxgold`
(không cần bật server Flask) và dùng chung CSDL SQLite `data/fxgold.db` với REST API.

```
Nguồn (API) → collector → processing → SQLite (db.py) → analysis → backend.py → Streamlit
                                                              ↘ api.py (REST, dùng riêng nếu cần)
```

## Chạy

Cần Python 3.10 trở lên.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Lần đầu CSDL trống: mỗi trang hiện hai nút, **Nạp dữ liệu có sẵn** (đọc `data/fxgold_prices.csv`, chạy được khi
không có Internet) hoặc **Tải từ API** (cần Internet). Sau đó nút **Cập nhật từ API** ở trang Tổng quan cập nhật dữ liệu mới.

## Các trang

| Trang | Chức năng |
|---|---|
| `app.py` Tổng quan | Giá mới nhất và % thay đổi của 11 mã, nút cập nhật từ API, biểu đồ gần đây, ghi chú nguồn dữ liệu |
| `pages/1_Tra_cuu.py` | Lọc theo mã, ngày, nguồn, khoảng giá, từ khóa; xem bảng; tải CSV |
| `pages/2_Bieu_do.py` | Biểu đồ đường, chuẩn hóa về 100 để so sánh, MA7/MA30, % thay đổi, độ biến động, tương quan |
| `pages/3_Thong_ke.py` | Thống kê kỳ (đầu/cuối, cao/thấp + ngày, trung bình), thay đổi theo mốc 7/30/90 ngày, 6 tháng, 1 năm, tăng giảm theo tháng/quý/năm |
| `pages/4_Quan_ly_du_lieu.py` | Thêm, sửa, xóa bản ghi; nhập CSV; xuất toàn bộ CSDL |

## Cấu trúc file mới

```
app.py, pages/            các trang Streamlit
components/common.py      cấu hình trang, định dạng số, thông báo, xử lý CSDL trống
components/filters.py     bộ lọc thanh bên
backend.py                CỔNG NỐI giao diện ↔ package fxgold (đổi tên cột, thêm dấu tiếng Việt)
```

Package `fxgold` (src/) **không bị sửa**. Giao diện chỉ gọi qua `backend.py`; nếu backend đổi tên hàm hoặc cột, chỉ sửa file đó.

## Lưu ý về dữ liệu

- Mỗi mã có đúng một giá mỗi ngày (không có giá mua / bán).
- Tỷ giá là VND cho 1 đơn vị ngoại tệ. Vàng thế giới tính bằng USD/oz, vàng quy đổi bằng VND/lượng. Đây **không phải giá SJC/DOJI trong nước**.
- Bản ghi từ API được ghi bằng UPSERT: sửa hoặc xóa bản ghi nguồn API sẽ bị ghi đè / tải lại ở lần cập nhật sau. Bản ghi nhập thủ công (`manual`) thì giữ nguyên.
- Nếu CSDL có dòng nguồn `demo` (từ `scripts/make_demo_data.py`), mỗi trang hiện cảnh báo dữ liệu giả lập.
