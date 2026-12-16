@echo off
REM Chạy trên MÁY CÓ MẠNG (cùng phiên bản Python + Windows 64-bit với máy đích) để tải gói mang sang máy không mạng.
cd /d %~dp0
python -m pip download -r requirements.txt -d wheels
echo Copy ca thu muc (gom wheels\) sang may dich roi chay setup.bat
pause
