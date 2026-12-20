@echo off
chcp 65001 >nul
REM B06 开发者工具箱的最小入口，后续批次会继续增加迁移、清理和数据库检查选项。
set "PROJECT_ROOT=%~dp0"
cd /d "%PROJECT_ROOT%"
set "PYTHONIOENCODING=utf-8"
set "CONDA_RUN=conda"
if defined CONDA_EXE set "CONDA_RUN=%CONDA_EXE%"
if not defined CONDA_EXE if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" set "CONDA_RUN=%USERPROFILE%\anaconda3\condabin\conda.bat"
echo [1] 检查开发环境
echo [2] 查看进程状态
echo [3] 停止本次开发进程
set /p "CHOICE=请输入选项: "
if "%CHOICE%"=="1" call "%CONDA_RUN%" run --no-capture-output -n telco_churn python "%PROJECT_ROOT%scripts\launcher.py" check
if "%CHOICE%"=="2" call "%CONDA_RUN%" run --no-capture-output -n telco_churn python "%PROJECT_ROOT%scripts\launcher.py" status
if "%CHOICE%"=="3" call "%CONDA_RUN%" run --no-capture-output -n telco_churn python "%PROJECT_ROOT%scripts\launcher.py" stop
pause
