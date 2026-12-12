@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo ========================================================
echo        LyricFlow AI - AI 작곡 ^& 가사 다듬기 스튜디오
echo ========================================================
echo.

REM --- Python 찾기: PYTHON 환경변수 > miniconda/anaconda 기본 경로 > PATH의 python > py 런처 ---
REM (실제로 실행해 보고 고름: Windows 스토어의 가짜 python.exe는 건너뜀)
set "PY="
if defined PYTHON set PY="%PYTHON%"
if not defined PY if exist "%USERPROFILE%\miniconda3\python.exe" set PY="%USERPROFILE%\miniconda3\python.exe"
if not defined PY if exist "%USERPROFILE%\anaconda3\python.exe" set PY="%USERPROFILE%\anaconda3\python.exe"
if not defined PY (
    python -c "import sys" > nul 2>&1 && set "PY=python"
)
if not defined PY (
    py -3 -c "import sys" > nul 2>&1 && set "PY=py -3"
)
if not defined PY (
    echo [오류] Python을 찾을 수 없습니다. Python 3.10 이상을 설치하거나
    echo        PYTHON 환경변수에 python.exe 경로를 지정해 주세요.
    pause
    exit /b 1
)

REM --- 필수 패키지 확인 ---
%PY% -c "import fastapi, uvicorn, edge_tts" > nul 2>&1
if errorlevel 1 (
    echo 필요한 패키지를 설치합니다: pip install -r requirements.txt
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [오류] 패키지 설치에 실패했습니다.
        pause
        exit /b 1
    )
)

echo 서버를 시작합니다... 주소: http://127.0.0.1:8000
echo 종료하려면 이 창에서 Ctrl+C 를 누르세요.
echo.

REM 서버가 뜰 시간을 잠깐 준 뒤 브라우저 열기
start "" cmd /c "timeout /t 3 > nul & start http://127.0.0.1:8000"
%PY% main.py
pause
