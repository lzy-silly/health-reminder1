@echo off
chcp 65001 >nul
rem 健康提醒启动脚本（Windows）
cd /d %~dp0
where python >nul 2>nul
if %errorlevel%==0 (
    python main.py
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        py main.py
    ) else (
        echo [错误] 未找到 Python，请先安装 Python 3.8+ 并勾选 "Add to PATH"
        pause
    )
)
