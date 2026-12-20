"""开发控制台的统一输出工具。

这个文件只负责把状态排版成容易看懂的中文文字。它不启动服务、不读取数据库，
也不保存密码。启动器和环境检查脚本都调用这里，避免每个脚本各写一套输出格式。
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Iterable


# 区块开始：控制台颜色和基础输出。无颜色终端会自动退化为普通文字。
_USE_COLOR = os.environ.get("NO_COLOR") is None and (
    os.environ.get("TERM", "") != "dumb" or os.environ.get("WT_SESSION")
)
_COLORS = {
    "reset": "\033[0m",
    "cyan": "\033[36m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "red": "\033[31m",
    "gray": "\033[90m",
}


def color(text: str, tone: str) -> str:
    """给文字加颜色，重定向到文件或纯文本终端时不输出控制字符。"""

    if not _USE_COLOR or tone not in _COLORS:
        return text
    return f"{_COLORS[tone]}{text}{_COLORS['reset']}"


def print_header(title: str, subtitle: str = "") -> None:
    """输出每次开发启动都能看到的标题区。"""

    print("=" * 72)
    print(color(f"留客台 / {title}", "cyan"))
    if subtitle:
        print(subtitle)
    print("=" * 72)


def print_step(number: int, total: int, status: str, message: str) -> None:
    """输出统一的步骤行，避免用户点击后看不到系统是否有响应。"""

    if status in {"完成", "就绪", "运行中"}:
        tone = "green"
    elif status in {"跳过", "待接入", "警告"}:
        tone = "yellow"
    else:
        tone = "red"
    # 颜色控制符不占屏幕宽度，先按原文字计算空格，避免彩色终端里的列错位。
    padding = " " * max(1, 8 - len(status))
    print(f"[{number}/{total}] {color(status, tone)}{padding} {message}")


def print_kv(items: Iterable[tuple[str, str]]) -> None:
    """按两列打印状态信息，密码和密钥不会从这里自动显示。"""

    for name, value in items:
        print(f"{name:<14} {value}")


def print_success(message: str) -> None:
    print(color(f"[完成] {message}", "green"))


def print_warning(message: str) -> None:
    print(color(f"[提示] {message}", "yellow"))


def print_error(message: str) -> None:
    print(color(f"[错误] {message}", "red"))


def log_line(log_path: Path, message: str) -> None:
    """把不含密码的运行信息写到开发日志，并在需要时创建父目录。"""

    log_path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with log_path.open("a", encoding="utf-8") as stream:
        stream.write(f"[{stamp}] {message}\n")


# 区块结束：控制台颜色和基础输出。
