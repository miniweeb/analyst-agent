# Hướng dẫn cài đặt (Windows, có thể không cần mạng)

> Chỉ cài trên **máy cá nhân** để thử với dữ liệu giả. Đưa lên máy công ty chỉ khi IT duyệt.

## 1. Python
- Cài Python 3.11–3.13 (64-bit) từ python.org, tích **Add python.exe to PATH**.
- Máy không được cài: dùng bản *Windows embeddable package* (giải nén là chạy) + `get-pip.py`.

## 2. Thư viện
- **Có mạng**: chạy `setup.bat`. Mặc định chỉ tải phần lõi (~30 MB). Cần đọc ảnh chụp BRD thì chạy `setup.bat ocr` (thêm ~85 MB).
- **Không mạng**: trên máy có mạng (cùng phiên bản Python) chạy `tai_wheels.bat` → copy cả thư mục (có `wheels\`) sang máy đích → chạy `setup.bat` (tự cài từ `wheels\`).
- `setup.bat` cũng sinh dữ liệu giả, catalog giả và chạy toàn bộ test – phải thấy `... passed`.

## 3. OCR (chỉ cần nếu đọc ảnh)
- Cài **Tesseract** bản Windows của UB Mannheim (github.com/UB-Mannheim/tesseract/wiki), khi cài chọn thêm ngôn ngữ **Vietnamese**.
- Không cài được: giải nén Tesseract vào `tools\Tesseract-OCR\` trong thư mục dự án, copy `vie.traineddata` vào `tools\Tesseract-OCR\tessdata\`.
- Đường dẫn khác: đặt biến môi trường `TESSERACT_CMD=đường\dẫn\tesseract.exe`.

## 4. Chạy
- `demo_mapping.bat` → tạo và mở `out\map_demo.xlsx` (sheet MAP từ BRD mẫu + SQL BC01 mẫu trong `colfinder\vi_du_mapping\`). Muốn thử BRD/SQL khác: sửa 2 file đó.
- `run.bat` → trình duyệt mở http://127.0.0.1:8765 (chỉ máy mình truy cập được).
- Dòng lệnh: xem `README.md`.

## 5. Kết nối Oracle (khi được phép)
- `pip install oracledb` (chế độ thin, **không cần** cài Oracle Client).
- `python -m colfinder harvest --dsn host:1521/service --user USER --owner SCHEMA1 --owner SCHEMA2`
- Không được cài driver: chạy câu `HARVEST_SQL` (trong `colfinder/catalog.py`) bằng Toad → Export CSV → `python -m colfinder import-csv file.csv`.

## Gỡ
Xóa cả thư mục. Không ghi gì vào registry hay ngoài thư mục (trừ Tesseract nếu cài bằng installer).
