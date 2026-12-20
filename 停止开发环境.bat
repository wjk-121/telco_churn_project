@echo off
chcp 65001 >nul
REM 只停止状态文件中记录的本次项目进程，绝不停止系统 MySQL。
set "PROJECT_ROOT=%~dp0"
cd /d "%PROJECT_ROOT%"
set "PYTHONIOENCODING=utf-8"
set "CONDA_RUN=conda"
if defined CONDA_EXE set "CONDA_RUN=%CONDA_EXE%"
if not defined CONDA_EXE if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" set "CONDA_RUN=%USERPROFILE%\anaconda3\condabin\conda.bat"
call "%CONDA_RUN%" run --no-capture-output -n telco_churn python "%PROJECT_ROOT%scripts\launcher.py" stop
if errorlevel 1 pause
