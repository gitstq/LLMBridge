"""
LLMBridge 数据库管理模块 - 用量统计与日志记录
Database management module - Usage statistics and logging
"""

import json
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional


class Database:
    """SQLite数据库管理器"""

    def __init__(self, db_path: str = "llmbridge.db"):
        self.db_path = db_path
        self._init_tables()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def _init_tables(self) -> None:
        """初始化数据库表"""
        conn = self._get_conn()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS request_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    account_index INTEGER,
                    request_id TEXT,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    total_tokens INTEGER DEFAULT 0,
                    latency_ms REAL DEFAULT 0,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    ip_address TEXT,
                    stream BOOLEAN DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    total_requests INTEGER DEFAULT 0,
                    success_requests INTEGER DEFAULT 0,
                    failed_requests INTEGER DEFAULT 0,
                    total_prompt_tokens INTEGER DEFAULT 0,
                    total_completion_tokens INTEGER DEFAULT 0,
                    total_tokens INTEGER DEFAULT 0,
                    avg_latency_ms REAL DEFAULT 0,
                    PRIMARY KEY (date, provider, model)
                );

                CREATE TABLE IF NOT EXISTS account_stats (
                    provider TEXT NOT NULL,
                    account_index INTEGER NOT NULL,
                    total_requests INTEGER DEFAULT 0,
                    success_requests INTEGER DEFAULT 0,
                    failed_requests INTEGER DEFAULT 0,
                    last_used REAL,
                    avg_latency_ms REAL DEFAULT 0,
                    PRIMARY KEY (provider, account_index)
                );

                CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON request_logs(timestamp);
                CREATE INDEX IF NOT EXISTS idx_logs_provider ON request_logs(provider);
                CREATE INDEX IF NOT EXISTS idx_logs_model ON request_logs(model);
                CREATE INDEX IF NOT EXISTS idx_logs_status ON request_logs(status);
            """)
            conn.commit()
        finally:
            conn.close()

    def log_request(
        self,
        provider: str,
        model: str,
        account_index: Optional[int],
        request_id: Optional[str],
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        status: str,
        error_message: Optional[str] = None,
        ip_address: Optional[str] = None,
        stream: bool = False,
    ) -> None:
        """记录请求日志"""
        total_tokens = prompt_tokens + completion_tokens
        conn = self._get_conn()
        try:
            conn.execute(
                """INSERT INTO request_logs
                (timestamp, provider, model, account_index, request_id,
                 prompt_tokens, completion_tokens, total_tokens,
                 latency_ms, status, error_message, ip_address, stream)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    time.time(),
                    provider,
                    model,
                    account_index,
                    request_id,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    latency_ms,
                    status,
                    error_message,
                    ip_address,
                    int(stream),
                ),
            )

            # 更新每日统计
            today = datetime.now().strftime("%Y-%m-%d")
            conn.execute(
                """INSERT INTO daily_stats
                (date, provider, model, total_requests, success_requests,
                 failed_requests, total_prompt_tokens, total_completion_tokens,
                 total_tokens, avg_latency_ms)
                VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, provider, model) DO UPDATE SET
                    total_requests = total_requests + 1,
                    success_requests = success_requests + ?,
                    failed_requests = failed_requests + ?,
                    total_prompt_tokens = total_prompt_tokens + ?,
                    total_completion_tokens = total_completion_tokens + ?,
                    total_tokens = total_tokens + ?,
                    avg_latency_ms = (avg_latency_ms * (total_requests - 1) + ?) / total_requests""",
                (
                    today,
                    provider,
                    model,
                    1 if status == "success" else 0,
                    1 if status == "error" else 0,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    latency_ms,
                    1 if status == "success" else 0,
                    1 if status == "error" else 0,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    latency_ms,
                ),
            )

            # 更新账号统计
            if account_index is not None:
                conn.execute(
                    """INSERT INTO account_stats
                    (provider, account_index, total_requests, success_requests,
                     failed_requests, last_used, avg_latency_ms)
                    VALUES (?, ?, 1, ?, ?, ?, ?)
                    ON CONFLICT(provider, account_index) DO UPDATE SET
                        total_requests = total_requests + 1,
                        success_requests = success_requests + ?,
                        failed_requests = failed_requests + ?,
                        last_used = ?,
                        avg_latency_ms = (avg_latency_ms * (total_requests - 1) + ?) / total_requests""",
                    (
                        provider,
                        account_index,
                        1 if status == "success" else 0,
                        1 if status == "error" else 0,
                        time.time(),
                        latency_ms,
                        1 if status == "success" else 0,
                        1 if status == "error" else 0,
                        time.time(),
                        latency_ms,
                    ),
                )

            conn.commit()
        finally:
            conn.close()

    def get_daily_stats(
        self, days: int = 7, provider: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """获取每日统计"""
        conn = self._get_conn()
        try:
            since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            query = "SELECT * FROM daily_stats WHERE date >= ?"
            params: list = [since]
            if provider:
                query += " AND provider = ?"
                params.append(provider)
            query += " ORDER BY date DESC, provider, model"
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_account_stats(self, provider: Optional[str] = None) -> List[Dict[str, Any]]:
        """获取账号统计"""
        conn = self._get_conn()
        try:
            query = "SELECT * FROM account_stats"
            params: list = []
            if provider:
                query += " WHERE provider = ?"
                params.append(provider)
            query += " ORDER BY provider, account_index"
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_recent_logs(
        self, limit: int = 50, provider: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """获取最近请求日志"""
        conn = self._get_conn()
        try:
            query = "SELECT * FROM request_logs"
            params: list = []
            if provider:
                query += " WHERE provider = ?"
                params.append(provider)
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(query, params).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["datetime"] = datetime.fromtimestamp(d["timestamp"]).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                result.append(d)
            return result
        finally:
            conn.close()

    def get_summary_stats(self) -> Dict[str, Any]:
        """获取汇总统计"""
        conn = self._get_conn()
        try:
            total = conn.execute(
                "SELECT COUNT(*) as cnt FROM request_logs"
            ).fetchone()
            success = conn.execute(
                "SELECT COUNT(*) as cnt FROM request_logs WHERE status='success'"
            ).fetchone()
            failed = conn.execute(
                "SELECT COUNT(*) as cnt FROM request_logs WHERE status='error'"
            ).fetchone()
            tokens = conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) as total FROM request_logs"
            ).fetchone()
            avg_latency = conn.execute(
                "SELECT COALESCE(AVG(latency_ms), 0) as avg FROM request_logs WHERE status='success'"
            ).fetchone()

            return {
                "total_requests": total["cnt"],
                "success_requests": success["cnt"],
                "failed_requests": failed["cnt"],
                "total_tokens": tokens["total"],
                "avg_latency_ms": round(avg_latency["avg"], 2),
                "success_rate": (
                    round(success["cnt"] / total["cnt"] * 100, 2)
                    if total["cnt"] > 0
                    else 0
                ),
            }
        finally:
            conn.close()

    def cleanup_old_logs(self, days: int = 30) -> int:
        """清理旧日志"""
        conn = self._get_conn()
        try:
            cutoff = time.time() - days * 86400
            cursor = conn.execute(
                "DELETE FROM request_logs WHERE timestamp < ?", (cutoff,)
            )
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()
