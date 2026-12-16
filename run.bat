@echo off
cd /d %~dp0
start "" http://127.0.0.1:8765
.venv\Scripts\python webui.py 8765
