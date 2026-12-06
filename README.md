# Theo dõi tỷ giá & giá vàng
```
Nguồn (API) → collector → processing → SQLite (db.py) → analysis → REST API (api.py) → Front end
```

## Nguồn dữ liệu
| Dữ liệu | Nguồn | Ghi chú |
|---|---|---|
| Tỷ giá chéo EUR, JPY, GBP, CNY, KRW, AUD, SGD, THB so với USD | [Frankfurter API](https://frankfurter.dev) (tỷ giá ECB) | Miễn phí, không cần key, chỉ ngày làm việc. **ECB không có VND** |
| USD/VND | Yahoo Finance, mã `VND=X` (cột `source` = `yahoo`; ngoại tệ khác = `frankfurter+yahoo`) | Endpoint không chính thức. Các ngoại tệ khác quy đổi: VND/X = (VND/USD) ÷ (X/USD) |
| Vàng thế giới USD/oz | Yahoo Finance, mã `GC=F` | Endpoint không chính thức |
| Vàng quy đổi VND/lượng | `USD/oz × USD/VND × 37,5 / 31,1035` | Không phải giá SJC/DOJI trong nước |
| Dữ liệu bổ sung | Nhập tay / CSV qua API | Ví dụ giá vàng SJC |

## Cài đặt và chạy
Python ≥ 3.10.
```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_api.py                                    # http://127.0.0.1:8000
curl -X POST localhost:8000/api/sync -H "Content-Type: application/json" -d '{"years":2}'   # tải dữ liệu thật
# PowerShell: Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/sync -ContentType "application/json" -Body '{"years":2}'
curl "localhost:8000/api/series?codes=USD,EUR&rebase=1"
```
Biến môi trường: `FXGOLD_DB` (mặc định `data/fxgold.db`), `HOST`, `PORT`, `CORS_ORIGIN`, `DEBUG`.
Chạy thử không Internet: `python scripts/make_demo_data.py` (dữ liệu **giả lập**, nguồn ghi là `demo`).

## Cơ sở dữ liệu (`schema.sql`)
- `assets(code PK, name, kind, unit)`
- `prices(id PK, asset_code FK, date, value CHECK>0, source, note, created_at, UNIQUE(asset_code,date))`

Ghi dữ liệu từ API dùng UPSERT nên đồng bộ nhiều lần không bị trùng.

## Cấu trúc
```
run_api.py                 điểm chạy server
schema.sql                 schema CSDL
docs/API.md                tài liệu endpoint cho front end
src/fxgold/collector.py    gọi API nguồn
src/fxgold/processing.py   làm sạch, quy đổi, điền ngày
src/fxgold/db.py           SQLite + CRUD + lọc
src/fxgold/analysis.py     thống kê (tăng/giảm theo kỳ, biến động, tương quan, MA)
src/fxgold/service.py      điều phối đồng bộ, nhập CSV
src/fxgold/api.py          REST API
scripts/make_demo_data.py  dữ liệu giả lập
tests/                     18 test (pytest, chạy offline)
```

## Kiểm thử
`pytest -q` – parse API, quy đổi, làm sạch, CRUD, ràng buộc CSDL, lọc, UPSERT, nhập CSV, đồng bộ (thành công/lỗi mạng), thống kê, các endpoint và CORS. Các test dùng dữ liệu mẫu, chưa gọi API thật.

## Hạn chế
Yahoo là endpoint không chính thức; ECB không có cuối tuần (điền bằng giá gần nhất); giá quy đổi khác giá niêm yết trong nước; chưa có xác thực cho API.

## Giao diện (Streamlit)
```bash
streamlit run app.py
```
Giao diện import trực tiếp package `fxgold`, dùng chung `data/fxgold.db` với REST API. Chi tiết: [docs/FRONTEND.md](docs/FRONTEND.md).
