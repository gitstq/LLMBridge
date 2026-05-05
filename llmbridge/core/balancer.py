"""
LLMBridge 负载均衡模块 - 智能账号轮询与权重调度
Load balancing module - Smart account rotation and weighted scheduling
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..core.config import AccountConfig


@dataclass
class AccountState:
    """账号运行时状态"""
    config: AccountConfig
    active_requests: int = 0
    total_requests: int = 0
    success_count: int = 0
    fail_count: int = 0
    total_latency_ms: float = 0.0
    last_used: float = 0.0
    last_error: Optional[str] = None
    cooldown_until: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def avg_latency_ms(self) -> float:
        return self.total_latency_ms / self.success_count if self.success_count > 0 else 0.0

    @property
    def success_rate(self) -> float:
        total = self.success_count + self.fail_count
        return self.success_count / total if total > 0 else 1.0

    @property
    def is_available(self) -> bool:
        if not self.config.enabled:
            return False
        if self.active_requests >= self.config.max_concurrent:
            return False
        if time.time() < self.cooldown_until:
            return False
        return True

    @property
    def score(self) -> float:
        """综合评分 - 用于负载均衡选择（越高越优先）"""
        if not self.is_available:
            return -1.0

        # 基础权重
        base_score = self.config.weight * 100.0

        # 成功率加成
        base_score *= (0.5 + 0.5 * self.success_rate)

        # 延迟惩罚（延迟越低越好）
        if self.avg_latency_ms > 0:
            latency_factor = max(0.1, 1.0 - (self.avg_latency_ms / 30000.0))
            base_score *= latency_factor

        # 并发惩罚（已用并发越多，分数越低）
        concurrency_ratio = self.active_requests / max(self.config.max_concurrent, 1)
        base_score *= (1.0 - 0.5 * concurrency_ratio)

        # 冷却期惩罚
        if self.cooldown_until > time.time():
            base_score *= 0.1

        return base_score


class LoadBalancer:
    """智能负载均衡器"""

    def __init__(self):
        self._providers: Dict[str, List[AccountState]] = {}
        self._lock = threading.Lock()

    def register_provider(
        self, provider: str, accounts: List[AccountConfig]
    ) -> None:
        """注册provider的账号列表"""
        with self._lock:
            self._providers[provider] = [
                AccountState(config=acc) for acc in accounts
            ]

    def acquire_account(self, provider: str) -> Optional[Tuple[int, AccountState]]:
        """获取一个可用账号（加权选择）"""
        with self._lock:
            accounts = self._providers.get(provider, [])
            if not accounts:
                return None

            # 筛选可用账号并按评分排序
            available = [(i, acc) for i, acc in enumerate(accounts) if acc.is_available]
            if not available:
                return None

            # 按score降序排列
            available.sort(key=lambda x: x[1].score, reverse=True)
            idx, account = available[0]

            account.active_requests += 1
            account.last_used = time.time()
            return (idx, account)

    def release_account(
        self,
        provider: str,
        account_index: int,
        success: bool,
        latency_ms: float,
        error: Optional[str] = None,
    ) -> None:
        """释放账号并更新状态"""
        with self._lock:
            accounts = self._providers.get(provider, [])
            if account_index < len(accounts):
                account = accounts[account_index]
                account.active_requests -= 1
                account.total_requests += 1

                if success:
                    account.success_count += 1
                    account.total_latency_ms += latency_ms
                    account.last_error = None
                else:
                    account.fail_count += 1
                    account.last_error = error
                    # 连续失败时增加冷却时间
                    if account.fail_count > 3:
                        cooldown = min(300, 30 * (account.fail_count - 2))
                        account.cooldown_until = time.time() + cooldown

    def get_provider_status(self, provider: str) -> List[Dict]:
        """获取provider下所有账号的状态"""
        with self._lock:
            accounts = self._providers.get(provider, [])
            return [
                {
                    "index": i,
                    "enabled": acc.config.enabled,
                    "weight": acc.config.weight,
                    "max_concurrent": acc.config.max_concurrent,
                    "active_requests": acc.active_requests,
                    "total_requests": acc.total_requests,
                    "success_count": acc.success_count,
                    "fail_count": acc.fail_count,
                    "success_rate": round(acc.success_rate * 100, 2),
                    "avg_latency_ms": round(acc.avg_latency_ms, 2),
                    "is_available": acc.is_available,
                    "last_error": acc.last_error,
                    "score": round(acc.score, 2),
                }
                for i, acc in enumerate(accounts)
            ]

    def get_all_status(self) -> Dict[str, List[Dict]]:
        """获取所有provider的状态"""
        result = {}
        with self._lock:
            for provider in self._providers:
                result[provider] = self.get_provider_status(provider)
        return result

    def reset_account(self, provider: str, account_index: int) -> bool:
        """重置指定账号的状态"""
        with self._lock:
            accounts = self._providers.get(provider, [])
            if account_index < len(accounts):
                acc = accounts[account_index]
                acc.fail_count = 0
                acc.cooldown_until = 0
                acc.last_error = None
                acc.active_requests = 0
                return True
        return False

    def get_stats(self) -> Dict:
        """获取负载均衡器统计信息"""
        total_accounts = 0
        available_accounts = 0
        active_requests = 0

        with self._lock:
            for accounts in self._providers.values():
                for acc in accounts:
                    total_accounts += 1
                    if acc.is_available:
                        available_accounts += 1
                    active_requests += acc.active_requests

        return {
            "total_providers": len(self._providers),
            "total_accounts": total_accounts,
            "available_accounts": available_accounts,
            "active_requests": active_requests,
        }
