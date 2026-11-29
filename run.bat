rem ZhouSys提醒您，本程序由AI生成
@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title 自律使用电脑

rem ---------- 1. 找 Python ----------
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo [X] 没找到 Python。
    echo     请先安装 Python 3.8 或更高版本，安装时勾选 "Add Python to PATH"。
    echo     Windows 7 最高只能装 Python 3.8。
    echo.
    pause
    exit /b 1
)

rem ---------- 2. 版本 >= 3.8 ----------
python -c "import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 (
    echo.
    echo [X] Python 版本太低。需要 3.8 或更高，Windows 7 请装 Python 3.8.10。
    python -c "import sys; print('      当前版本:', sys.version)"
    echo.
    pause
    exit /b 1
)

rem ---------- 3. 文件是否齐全 ----------
set MISSING=
for %%F in (
    app\__init__.py
    app\main_window.py
    app\engine.py
    app\store.py
    app\theme.py
    app\widgets.py
    app\dialogs.py
    app\float_window.py
    app\lock_window.py
    app\platform_utils.py
    app\pages\__init__.py
    app\pages\base.py
    app\pages\common.py
    app\pages\me.py
    app\pages\pomodoro.py
    app\pages\sleep.py
    app\pages\stats.py
    app\pages\supervise.py
) do (
    if not exist "%%F" set MISSING=!MISSING! %%F
)

if defined MISSING (
    echo.
    echo [X] 程序文件不完整，缺少：
    echo      !MISSING!
    echo.
    echo     多半是拷贝或解压时漏了文件。请把整个文件夹重新复制一遍，
    echo     不要只拷 main.py，解压时也要确保 app 文件夹一起出来。
    echo.
    pause
    exit /b 1
)

rem ---------- 4. 依赖 ----------
python -c "import PyQt5" >nul 2>nul
if errorlevel 1 (
    echo.
    echo [!] 缺少 PyQt5，正在安装...
    python -m pip install PyQt5
    python -c "import PyQt5" >nul 2>nul
    if errorlevel 1 (
        echo.
        echo [X] 安装失败。请手动执行：
        echo     python -m pip install PyQt5 -i https://pypi.tuna.tsinghua.edu.cn/simple
        echo.
        pause
        exit /b 1
    )
)

rem ---------- 5. 启动 ----------
python main.py
if errorlevel 1 (
    echo.
    echo 程序异常退出，上面是错误信息，把这段文字发给我就能定位。
    echo.
    pause
)
