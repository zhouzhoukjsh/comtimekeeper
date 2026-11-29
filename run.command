#!/bin/bash
# ZhouSys提醒您，本程序由AI生成
# macOS 启动脚本：双击运行（Finder 里会被当成可执行文件）
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
    echo "[X] 没找到 python3。请先安装 Python 3.8 或更高版本：https://www.python.org/downloads/"
    read -r -p "按回车关闭…"
    exit 1
fi

python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "[X] Python 版本太低，需要 3.8 或更高。"
    python3 -c "import sys; print('    当前:', sys.version)"
    read -r -p "按回车关闭…"
    exit 1
fi

if ! python3 -c "import PyQt5" 2>/dev/null; then
    echo "[!] 缺少 PyQt5，正在安装…"
    python3 -m pip install PyQt5 || {
        echo "[X] 安装失败，请手动执行：python3 -m pip install PyQt5"
        read -r -p "按回车关闭…"
        exit 1
    }
fi

exec python3 main.py "$@"
