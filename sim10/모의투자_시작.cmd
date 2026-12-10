@echo off
chcp 65001 >nul
title KIS paper-trading daemon - do not close
cd /d C:\stockinvesting\sim10
set PYTHONIOENCODING=utf-8
"C:\Users\JinYoung\AppData\Local\Python\pythoncore-3.15-64\python.exe" live_run.py daemon
pause
