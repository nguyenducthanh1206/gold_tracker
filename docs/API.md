# Tài liệu REST API

Base URL mặc định: `http://127.0.0.1:8000`. Mọi phản hồi là JSON; lỗi có dạng `{"error": "..."}`.
CORS bật sẵn (`*`, đổi bằng biến môi trường `CORS_ORIGIN`). Ngày dùng định dạng `yyyy-mm-dd`.
Mã tài sản (`code`): `USD EUR JPY GBP CNY KRW AUD SGD THB` (VND cho 1 đơn vị), `XAU_USD` (USD/oz), `XAU_VND` (VND/lượng).

## Chung
| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/health` | `{status, records, date_from, date_to}` |
| GET | `/api/assets` | Danh mục mã: `code,name,kind,unit` |
| GET | `/api/latest?codes=` | Giá mới nhất mỗi mã + `change_pct` so với ngày trước |

## CRUD dữ liệu giá
| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/prices` | Tìm kiếm/lọc. Query: `codes` (phân tách dấu phẩy), `start`, `end`, `source`, `min_value`, `max_value`, `limit` (≤5000, mặc định 500), `offset`. Trả `{total,limit,offset,items[]}` |
| GET | `/api/prices/{id}` | Một bản ghi (404 nếu không có) |
| POST | `/api/prices` | Thêm. Body `{asset_code,date,value,note?,source?}` → 201. 400 nếu trùng (mã, ngày), giá ≤ 0, mã không tồn tại |
| PUT/PATCH | `/api/prices/{id}` | Sửa. Body `{value?,date?,note?}` |
| DELETE | `/api/prices/{id}` | Xóa → 204 |

| GET | `/api/export.csv` | Tải CSV (UTF-8 BOM) với cùng bộ lọc như `/api/prices`; cột `asset_code,date,value,unit,source`. File này nhập lại được bằng `/api/import` |

## Thu thập / nhập dữ liệu
| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/api/sync` | Tải từ API công khai. Body `{years?: 2}` → `{fx,gold,errors[]}`. 502 nếu mọi nguồn đều lỗi |
| POST | `/api/import` | JSON `{rows:[{asset_code,date,value}]}` hoặc multipart `file` (CSV) → `{imported}` |

## Chuỗi thời gian và thống kê
Tất cả cần `codes=USD,EUR`; tùy chọn `start`, `end`. Chuỗi được điền liên tục theo ngày (cuối tuần lấy giá gần nhất).
| Đường dẫn | Kết quả |
|---|---|
| `/api/series[?rebase=1]` | `{dates:[], series:{USD:[...]}}` – dùng vẽ biểu đồ; `rebase=1` chuẩn hóa đầu kỳ = 100 để so sánh |
| `/api/stats/period-change` | Mỗi mã: giá đầu/cuối, thay đổi, % thay đổi, cao/thấp nhất (+ngày), trung bình |
| `/api/stats/multi-horizon` | % thay đổi 7 ngày / 30 ngày / 90 ngày / 6 tháng / 1 năm |
| `/api/stats/change-by-period?freq=month\|quarter\|year` | % tăng/giảm theo từng tháng/quý/năm |
| `/api/stats/volatility` | Độ biến động năm hóa (%) |
| `/api/stats/correlation` | Ma trận tương quan lợi suất ngày |
| `/api/stats/moving-average?windows=7,30` | Đường giá + MA |

Ví dụ: `GET /api/series?codes=USD,EUR&start=2025-01-01&rebase=1`

Lưu ý: tên khóa trong `period-change` và `change-by-period` hiện là tiếng Việt không dấu (`Ma`, `Gia dau ky`, `Thay doi (%)`, ...); nếu front end muốn tên tiếng Anh thì chỉnh trong `analysis.py`.
