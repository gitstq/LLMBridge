"""
LLMBridge 速率限制模块
Rate limiting module
"""

import threading
import time
from collections import defaultdict
from typing import Dict, Optional


class RateLimiter:
    """滑动窗口速率限制器"""

    def __init__(
        self,
        requests_per_minute: int = 20,
        tokens_per_minute: int = 100000,
        enabled: bool = True,
    ):
        self.requests_per_minute = requests_per_minute
        self.tokens_per_minute = tokens_per_minute
        self.enabled = enabled
        self._requests: Dict[str, list] = defaultdict(list)
        self._tokens: Dict[str, list] = defaultdict(list)
        self._lock = threading.Lock()

    def _cleanup_old(self, bucket: list, window: float = 60.0) -> list:
        """清理过期记录"""
        now = time.time()
        return [t for t in bucket if now - t < window]

    def check_request(self, key: str = "global") -> bool:
        """检查是否允许请求"""
        if not self.enabled:
            return True

        with self._lock:
            self._requests[key] = self._cleanup_old(self._requests[key])
            return len(self._requests[key]) < self.requests_per_minute

    def check_tokens(self, key: str, tokens: int) -> bool:
        """检查token配额"""
        if not self.enabled:
            return True

        with self._lock:
            self._tokens[key] = self._cleanup_old(self._tokens[key])
            used = sum(self._tokens[key])
            return (used + tokens) <= self.tokens_per_minute

    def record_request(self, key: str = "global") -> None:
        """记录请求"""
        if not self.enabled:
            return

        with self._lock:
            self._requests[key].append(time.time())

    def record_tokens(self, key: str, tokens: int) -> None:
        """记录token使用"""
        if not self.enabled:
            return

        with self._lock:
            self._tokens[key].append((time.time(), tokens))

    def _cleanup_old_tokens(self, bucket: list, window: float = 60.0) -> list:
        """清理过期的token记录"""
        now = time.time()
        return [(t, v) for t, v in bucket if now - t < window]

    def get_usage(self, key: str = "global") -> Dict:
        """获取使用情况"""
        with self._lock:
            req_bucket = self._cleanup_old(self._requests[key])
            tok_bucket = self._cleanup_old_tokens(self._tokens[key])
            used_tokens = sum(v for _, v in tok_bucket)
            return {
                "requests_used": len(req_bucket),
                "requests_limit": self.requests_per_minute,
                "requests_remaining": max(
                    0, self.requests_per_minute - len(req_bucket)
                ),
                "tokens_used": used_tokens,
                "tokens_limit": self.tokens_per_minute,
                "tokens_remaining": max(
                    0, self.tokens_per_minute - used_tokens
                ),
            }

    def reset(self, key: Optional[str] = None) -> None:
        """重置计数器"""
        with self._lock:
            if key:
                self._requests.pop(key, None)
                self._tokens.pop(key, None)
            else:
                self._requests.clear()
                self._tokens.clear()
