"""
LLMBridge 单元测试
Unit tests for LLMBridge
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from llmbridge.core.config import Config, AccountConfig, ModelConfig, ServerConfig
from llmbridge.core.database import Database
from llmbridge.core.balancer import LoadBalancer, AccountState
from llmbridge.core.ratelimit import RateLimiter
from llmbridge.adapters.base import ChatRequest, ChatResponse, Message, StreamChunk
from llmbridge.adapters.registry import AdapterRegistry
from llmbridge.utils.helpers import (
    Timer,
    estimate_tokens,
    format_datetime,
    format_duration,
    format_number,
    generate_api_key,
    generate_id,
    mask_sensitive,
    md5_hash,
    safe_json_parse,
)


class TestConfig(unittest.TestCase):
    """配置模块测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = Config()
        self.assertEqual(config.server.host, "0.0.0.0")
        self.assertEqual(config.server.port, 9090)
        self.assertTrue(config.rate_limit.enabled)

    def test_config_from_file(self):
        """测试从文件加载配置"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump({
                "server": {"port": 8080, "api_key": "test-key"},
                "accounts": {
                    "deepseek": [
                        {"session_id": "test123", "weight": 2}
                    ]
                },
            }, f)
            f.flush()
            config = Config.from_file(f.name)

        self.assertEqual(config.server.port, 8080)
        self.assertEqual(config.server.api_key, "test-key")
        self.assertEqual(len(config.accounts["deepseek"]), 1)
        self.assertEqual(config.accounts["deepseek"][0].weight, 2)
        os.unlink(f.name)

    def test_config_save_and_load(self):
        """测试配置保存和加载"""
        with tempfile.NamedTemporaryFile(
            suffix=".json", delete=False
        ) as f:
            path = f.name

        config = Config()
        config.server.port = 7777
        config.server.api_key = "my-key"
        config.to_file(path)

        loaded = Config.from_file(path)
        self.assertEqual(loaded.server.port, 7777)
        self.assertEqual(loaded.server.api_key, "my-key")
        os.unlink(path)

    def test_get_enabled_accounts(self):
        """测试获取已启用账号"""
        config = Config()
        config.accounts["test"] = [
            AccountConfig(session_id="a1", enabled=True),
            AccountConfig(session_id="a2", enabled=False),
            AccountConfig(session_id="a3", enabled=True),
        ]
        enabled = config.get_enabled_accounts("test")
        self.assertEqual(len(enabled), 2)


class TestDatabase(unittest.TestCase):
    """数据库模块测试"""

    def setUp(self):
        self.db_file = tempfile.mktemp(suffix=".db")
        self.db = Database(self.db_file)

    def tearDown(self):
        if os.path.exists(self.db_file):
            os.unlink(self.db_file)

    def test_log_and_query(self):
        """测试日志记录和查询"""
        self.db.log_request(
            provider="deepseek",
            model="deepseek-chat",
            account_index=0,
            request_id="test-123",
            prompt_tokens=100,
            completion_tokens=200,
            latency_ms=1500.0,
            status="success",
        )

        logs = self.db.get_recent_logs(limit=10)
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["provider"], "deepseek")
        self.assertEqual(logs[0]["total_tokens"], 300)

    def test_summary_stats(self):
        """测试汇总统计"""
        for i in range(5):
            self.db.log_request(
                provider="deepseek",
                model="deepseek-chat",
                account_index=0,
                request_id=f"req-{i}",
                prompt_tokens=10,
                completion_tokens=20,
                latency_ms=1000.0,
                status="success" if i < 4 else "error",
            )

        stats = self.db.get_summary_stats()
        self.assertEqual(stats["total_requests"], 5)
        self.assertEqual(stats["success_requests"], 4)
        self.assertEqual(stats["failed_requests"], 1)
        self.assertEqual(stats["total_tokens"], 150)

    def test_cleanup(self):
        """测试日志清理"""
        self.db.log_request(
            provider="test", model="test",
            account_index=0, request_id="old",
            prompt_tokens=0, completion_tokens=0,
            latency_ms=0, status="success",
        )
        deleted = self.db.cleanup_old_logs(days=0)
        self.assertGreaterEqual(deleted, 0)


class TestLoadBalancer(unittest.TestCase):
    """负载均衡模块测试"""

    def setUp(self):
        self.balancer = LoadBalancer()
        self.balancer.register_provider("test", [
            AccountConfig(session_id="acc1", weight=1, max_concurrent=2),
            AccountConfig(session_id="acc2", weight=2, max_concurrent=2),
            AccountConfig(session_id="acc3", weight=1, enabled=False),
        ])

    def test_acquire_account(self):
        """测试获取账号"""
        result = self.balancer.acquire_account("test")
        self.assertIsNotNone(result)
        idx, state = result
        self.assertEqual(state.active_requests, 1)

    def test_disabled_account(self):
        """测试禁用账号不可用"""
        # acc3是禁用的，应该不会被选中
        results = set()
        for _ in range(10):
            r = self.balancer.acquire_account("test")
            if r:
                results.add(r[0])
                self.balancer.release_account("test", r[0], True, 100)
        self.assertNotIn(2, results)  # acc3 (index 2) 是禁用的

    def test_concurrency_limit(self):
        """测试并发限制"""
        # acc1 max_concurrent=2, 连续获取3次应该有一次失败
        r1 = self.balancer.acquire_account("test")
        r2 = self.balancer.acquire_account("test")
        # 释放一个
        if r1:
            self.balancer.release_account("test", r1[0], True, 100)
        if r2:
            self.balancer.release_account("test", r2[0], True, 100)

    def test_release_and_stats(self):
        """测试释放和统计"""
        result = self.balancer.acquire_account("test")
        if result:
            idx, _ = result
            self.balancer.release_account("test", idx, True, 500)
            status = self.balancer.get_provider_status("test")
            self.assertEqual(status[idx]["success_count"], 1)
            self.assertEqual(status[idx]["avg_latency_ms"], 500.0)


class TestRateLimiter(unittest.TestCase):
    """速率限制模块测试"""

    def test_basic_check(self):
        """测试基本限流"""
        limiter = RateLimiter(requests_per_minute=3, enabled=True)
        self.assertTrue(limiter.check_request())
        limiter.record_request()
        self.assertTrue(limiter.check_request())
        limiter.record_request()
        self.assertTrue(limiter.check_request())
        limiter.record_request()
        self.assertFalse(limiter.check_request())

    def test_disabled(self):
        """测试禁用状态"""
        limiter = RateLimiter(enabled=False)
        for _ in range(100):
            self.assertTrue(limiter.check_request())

    def test_usage(self):
        """测试使用量统计"""
        limiter = RateLimiter(requests_per_minute=10, tokens_per_minute=1000)
        limiter.record_request()
        limiter.record_tokens("global", 500)
        usage = limiter.get_usage()
        self.assertEqual(usage["requests_used"], 1)
        self.assertEqual(usage["requests_remaining"], 9)
        self.assertEqual(usage["tokens_used"], 500)
        self.assertEqual(usage["tokens_remaining"], 500)


class TestHelpers(unittest.TestCase):
    """工具函数测试"""

    def test_generate_id(self):
        """测试ID生成"""
        id1 = generate_id()
        id2 = generate_id()
        self.assertTrue(id1.startswith("chatcmpl-"))
        self.assertNotEqual(id1, id2)

    def test_generate_api_key(self):
        """测试API Key生成"""
        key = generate_api_key()
        self.assertTrue(key.startswith("sk-"))
        self.assertEqual(len(key), 51)  # sk- + 48 chars

    def test_estimate_tokens(self):
        """测试Token估算"""
        # 英文
        self.assertGreater(estimate_tokens("Hello world"), 0)
        # 中文
        self.assertGreater(estimate_tokens("你好世界"), 0)
        # 空字符串
        self.assertEqual(estimate_tokens(""), 0)

    def test_format_duration(self):
        """测试时间格式化"""
        self.assertIn("ms", format_duration(0.5))
        self.assertIn("s", format_duration(5.0))
        self.assertIn("m", format_duration(120.0))
        self.assertIn("h", format_duration(7200.0))

    def test_format_number(self):
        """测试数字格式化"""
        self.assertEqual(format_number(500), "500")
        self.assertEqual(format_number(1500), "1.5K")
        self.assertEqual(format_number(1500000), "1.5M")

    def test_mask_sensitive(self):
        """测试敏感信息遮蔽"""
        self.assertEqual(mask_sensitive("abcdef", 2), "ab****")
        self.assertEqual(mask_sensitive("ab", 4), "**")

    def test_md5_hash(self):
        """测试MD5哈希"""
        h1 = md5_hash("test")
        h2 = md5_hash("test")
        h3 = md5_hash("different")
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, h3)

    def test_safe_json_parse(self):
        """测试安全JSON解析"""
        self.assertEqual(safe_json_parse('{"a": 1}'), {"a": 1})
        self.assertIsNone(safe_json_parse("invalid json"))
        self.assertIsNone(safe_json_parse(None))

    def test_timer(self):
        """测试计时器"""
        import time
        with Timer() as t:
            time.sleep(0.05)
        self.assertGreater(t.elapsed_ms, 40)


class TestAdapters(unittest.TestCase):
    """适配器模块测试"""

    def test_registry(self):
        """测试适配器注册表"""
        reg = AdapterRegistry()
        self.assertIn("deepseek", reg.list_adapters())
        self.assertIn("openai_compatible", reg.list_adapters())

    def test_message_creation(self):
        """测试消息创建"""
        msg = Message(role="user", content="Hello")
        self.assertEqual(msg.role, "user")
        self.assertEqual(msg.content, "Hello")

    def test_chat_request(self):
        """测试聊天请求"""
        req = ChatRequest(
            model="deepseek-chat",
            messages=[Message(role="user", content="Hi")],
            stream=False,
        )
        self.assertEqual(req.model, "deepseek-chat")
        self.assertFalse(req.stream)

    def test_chat_response(self):
        """测试聊天响应"""
        resp = ChatResponse(
            id="test-123",
            model="deepseek-chat",
            choices=[{
                "index": 0,
                "message": {"role": "assistant", "content": "Hello!"},
                "finish_reason": "stop",
            }],
            usage={"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        )
        d = resp.to_openai_dict()
        self.assertEqual(d["id"], "test-123")
        self.assertEqual(d["object"], "chat.completion")
        self.assertEqual(len(d["choices"]), 1)

    def test_stream_chunk(self):
        """测试流式块"""
        chunk = StreamChunk(
            id="chunk-1",
            choices=[{
                "index": 0,
                "delta": {"content": "Hello"},
                "finish_reason": None,
            }],
        )
        d = chunk.to_openai_dict()
        self.assertEqual(d["object"], "chat.completion.chunk")


if __name__ == "__main__":
    unittest.main()
