"""
LLMBridge 工具模块
Utility functions
"""

import hashlib
import json
import random
import string
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional


def generate_id(prefix: str = "chatcmpl") -> str:
    """生成唯一ID"""
    return f"{prefix}-{uuid.uuid4().hex[:29]}"


def generate_api_key(length: int = 48) -> str:
    """生成随机API Key"""
    chars = string.ascii_letters + string.digits
    return "sk-" + "".join(random.choices(chars, k=length))


def timestamp_now() -> int:
    """获取当前Unix时间戳"""
    return int(time.time())


def format_datetime(ts: Optional[float] = None) -> str:
    """格式化时间戳为可读字符串"""
    if ts is None:
        ts = time.time()
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def estimate_tokens(text: str) -> int:
    """粗略估算token数量（中英文混合约2.5字符=1token）"""
    if not text:
        return 0
    chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    other_chars = len(text) - chinese_chars
    return max(1, int(chinese_chars / 1.5 + other_chars / 4))


def mask_sensitive(text: str, visible_chars: int = 4) -> str:
    """遮蔽敏感信息"""
    if len(text) <= visible_chars:
        return "*" * len(text)
    return text[:visible_chars] + "*" * (len(text) - visible_chars)


def safe_json_parse(text: str) -> Optional[Dict]:
    """安全解析JSON"""
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None


def format_duration(seconds: float) -> str:
    """格式化持续时间"""
    if seconds < 1:
        return f"{seconds * 1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.0f}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m"


def format_number(num: int) -> str:
    """格式化大数字"""
    if num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    elif num >= 1_000:
        return f"{num / 1_000:.1f}K"
    return str(num)


def md5_hash(text: str) -> str:
    """计算MD5哈希"""
    return hashlib.md5(text.encode()).hexdigest()


class Timer:
    """计时器上下文管理器"""

    def __init__(self):
        self.start_time = 0.0
        self.end_time = 0.0
        self.elapsed_ms = 0.0

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, *args):
        self.end_time = time.time()
        self.elapsed_ms = (self.end_time - self.start_time) * 1000

    @property
    def elapsed(self) -> float:
        return self.elapsed_ms
