"""
日志模块
控制台彩色输出 + 文件轮转
"""

import sys
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

try:
    from colorama import Fore, Style, init as colorama_init
    colorama_init(autoreset=True)
    HAS_COLOR = True
except ImportError:
    HAS_COLOR = False


class ColoredFormatter(logging.Formatter):
    """控制台带颜色的日志格式"""

    COLORS = {
        logging.DEBUG: Fore.CYAN if HAS_COLOR else "",
        logging.INFO: Fore.GREEN if HAS_COLOR else "",
        logging.WARNING: Fore.YELLOW if HAS_COLOR else "",
        logging.ERROR: Fore.RED if HAS_COLOR else "",
        logging.CRITICAL: Fore.RED + Style.BRIGHT if HAS_COLOR else "",
    }
    RESET = Style.RESET_ALL if HAS_COLOR else ""

    def format(self, record):
        color = self.COLORS.get(record.levelno, "")
        msg = super().format(record)
        return f"{color}{msg}{self.RESET}"


def setup_logger(
    name="sentinel",
    level="INFO",
    log_dir="logs",
    max_bytes=10 * 1024 * 1024,
    backup_count=5,
    console_output=True,
):
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    if logger.handlers:
        return logger

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_fmt = ColoredFormatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S",
    )

    # 文件输出
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    fh = RotatingFileHandler(
        log_path / f"{name}.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    fh.setFormatter(fmt)
    fh.setLevel(logging.DEBUG)
    logger.addHandler(fh)

    # 控制台输出
    if console_output:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(console_fmt)
        ch.setLevel(getattr(logging, level.upper(), logging.INFO))
        logger.addHandler(ch)

    return logger


def get_logger(module_name=""):
    name = f"sentinel.{module_name}" if module_name else "sentinel"
    return logging.getLogger(name)
