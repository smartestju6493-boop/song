@echo off
chcp 65001 > nul
echo ========================================================
echo        LyricFlow AI - AI 작곡 & 가사 다듬기 스튜디오
echo ========================================================
echo.
echo 서버를 시작하고 브라우저를 엽니다...
echo 주소: http://127.0.0.1:8000
echo.

start "" "http://127.0.0.1:8000"
"C:\Users\GOOD\miniconda3\python.exe" main.py
pause
