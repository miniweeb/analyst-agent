@echo off
REM Demo mapping: BRD mau + SQL BC01 mau -> file Excel sheet MAP, tu mo bang Excel
cd /d %~dp0
if not exist out mkdir out
.venv\Scripts\python -m colfinder mapping colfinder\vi_du_mapping\brd.yaml colfinder\vi_du_mapping\bc01_general.sql --xlsx out\map_demo.xlsx
start "" out\map_demo.xlsx
pause
