@echo off
chcp 65001 >nul
REM 只启动后端、Redis 和模型健康进程，不启动 Vite 前端。
set "PROJECT_ROOT=%~dp0"
cd /d "%PROJECT_ROOT%"
set "PYTHONIOENCODING=utf-8"
set "CONDA_RUN=conda"
if defined CONDA_EXE set "CONDA_RUN=%CONDA_EXE%"
if not defined CONDA_EXE if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" set "CONDA_RUN=%USERPROFILE%\anaconda3\condabin\conda.bat"
call "%CONDA_RUN%" run --no-capture-output -n telco_churn python "%PROJECT_ROOT%scripts\launcher.py" backend-only
if errorlevel 1 pause
