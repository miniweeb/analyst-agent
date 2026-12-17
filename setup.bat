@echo off
REM Cài môi trường (chạy 1 lần). Mặc định chỉ cài lõi (~30 MB). Cần đọc ảnh BRD: setup.bat ocr. Có mạng: tải từ PyPI. Không mạng: dùng thư mục wheels\ (xem HUONG_DAN_CAI_DAT.md)
cd /d %~dp0
if not exist .venv python -m venv .venv
set REQ=-r requirements.txt
if /i "%1"=="ocr" set REQ=-r requirements.txt -r requirements-ocr.txt
if exist wheels (
  .venv\Scripts\pip install --no-index --find-links wheels %REQ%
) else (
  .venv\Scripts\pip install %REQ%
)
.venv\Scripts\python scripts\gen_data.py
.venv\Scripts\python scripts\gen_datalake.py
.venv\Scripts\python -m colfinder demo
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m analyst eval
echo.
echo Xong. Chay run.bat de mo giao dien.
pause
