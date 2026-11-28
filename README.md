<div align="center">
  <img src="docs/56-app-icon.png" width="92" alt="">
  <h1>ZhouSys自律使用电脑</h1>
  <h2>ComTimeKeeper</h2>
  <p>番茄专注   时间控制   长专注锁机</p>
  <p>
    <img alt="platform" src="https://img.shields.io/badge/Windows%20%7C%20Linux%20%7C%20macOS-16A05A?style=flat-square">
    <img alt="python" src="https://img.shields.io/badge/Python-3.8%2B-16A05A?style=flat-square">
    <img alt="local" src="https://img.shields.io/badge/offline-local%20only-93A0B3?style=flat-square">
  </p>
</div>

<img src="docs/57-main-renamed.png" width="100%" alt="主界面">

用番茄攒专注，用时间控制管住玩机，用锁机把注意力收回来。

## 功能

| 模块 | 功能 |
| :--- | :--- |
| **番茄专注** | 自定义轮次 / 固定循环 / 累计手动 / 累计固定，四种计时策略 |
| **时间控制** | 玩机总时长、指定应用、指定网站三类，超时全屏锁机 |
| **长专注** | 到点自动锁机，中途可攒下休息额度 |
| **睡眠** | 深夜到点自动锁机，正计时到你主动关闭 |
| **悬浮窗** | 常驻小窗显示剩余时间 |
| **积分** | 完成番茄、每日签到得分，跳过锁机扣积分 |
| **白名单** | 程序和网站放行，进白名单时不弹窗、不计时 |

## 截图

<p align="center">
  <img src="docs/01-pomodoro.png" width="49%" alt="番茄">
  <img src="docs/02-supervise-play.png" width="49%" alt="时间控制">
</p>
<p align="center">
  <img src="docs/23-lock.png" width="49%" alt="锁机">
  <img src="docs/05-stats.png" width="49%" alt="统计">
</p>
<p align="center">
  <img src="docs/36-float-large.png" width="300" alt="悬浮窗">
</p>

## 运行
### 基础方式
| 平台 | 方式 |
| :--- | :--- |
| Windows | `ComTimeKeeper.exe` |
| Debian-Linux | `comtimekeeper_1.0.0_all.deb` |
### 手动运行  
需要安装Python 3.8+ 和 PyQt5。

```bash
pip install PyQt5
python main.py
```

| 平台 | 方式 |
| :--- | :--- |
| Windows |`run.bat` |
| Linux | `./run.sh` |
| macOS |`run.command` |

macOS 首次运行会请求**辅助功能**权限，用来读取窗口标题。否则网页时间控制认不出网站。

## 数据

| 平台 | 位置 |
| :--- | :--- |
| Windows | `%APPDATA%\ComTimeKeeper\data.json` |
| Linux | `~/.local/share/ComTimeKeeper/data.json` |
| macOS | `~/Library/Application Support/ComTimeKeeper/data.json` |

删掉此文件就是全部重置。

## 说明

- 锁机是帮自己守约，不是防破解：应急退出快捷键一直可用，代价是扣积分
- 各平台的后台能力：Linux 走 X11，Windows 走 user32，macOS 走 `lsappinfo` + CoreGraphics
