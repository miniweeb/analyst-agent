@echo off
REM Cài môi trường (chạy 1 lần). Có mạng: tải từ PyPI. Không mạng: dùng thư mục wheels\ (xem HUONG_DAN_CAI_DAT.md)
cd /d %~dp0
if not exist .venv python -m venv .venv
if exist wheels (
  .venv\Scripts\pip install --no-index --find-links wheels -r requirements.txt
) else (
  .venv\Scripts\pip install -r requirements.txt
)
.venv\Scripts\python scripts\gen_data.py
.venv\Scripts\python -m colfinder demo
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m analyst eval
echo.
echo Xong. Chay run.bat de mo giao dien.
pause
