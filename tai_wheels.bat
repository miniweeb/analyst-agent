@echo off
REM Chạy trên MÁY CÓ MẠNG (cùng phiên bản Python + Windows 64-bit với máy đích) để tải gói mang sang máy không mạng.
cd /d %~dp0
set REQ=-r requirements.txt
if /i "%1"=="ocr" set REQ=-r requirements.txt -r requirements-ocr.txt
python -m pip download %REQ% -d wheels
echo Copy ca thu muc (gom wheels\) sang may dich roi chay setup.bat
pause
