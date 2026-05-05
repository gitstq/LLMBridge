"""
LLMBridge 日志模块
Logging utilities
"""

import logging
import sys
from typing import Optional


def setup_logger(
    name: str = "llmbridge",
    level: str = "INFO",
    log_file: Optional[str] = None,
) -> logging.Logger:
    """配置日志器"""
    logger = logging.getLogger(name)

    # 避免重复添加handler
    if logger.handlers:
        return logger

    log_format = (
        "\033[90m%(asctime)s\033[0m "
        "\033[36m[%(name)s]\033[0m "
        "\033[%(levelname_color)s%(levelname)s\033[0m "
        "%(message)s"
    )

    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "ERROR": logging.ERROR,
        "CRITICAL": logging.CRITICAL,
    }

    log_level = level_map.get(level.upper(), logging.INFO)
    logger.setLevel(log_level)

    # 控制台handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)

    # 自定义颜色格式
    class ColorFormatter(logging.Formatter):
        LEVEL_COLORS = {
            "DEBUG": "32",    # 绿色
            "INFO": "34",     # 蓝色
            "WARNING": "33",  # 黄色
            "ERROR": "31",    # 红色
            "CRITICAL": "35", # 紫色
        }

        def format(self, record):
            record.levelname_color = self.LEVEL_COLORS.get(
                record.levelname, "37"
            )
            return super().format(record)

    formatter = ColorFormatter(
        fmt=log_format,
        datefmt="%H:%M:%S",
    )
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件handler
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(log_level)
        file_formatter = logging.Formatter(
            fmt="%(asctime)s [%(name)s] %(levelname)s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)

    return logger


# 默认日志器
logger = setup_logger()
