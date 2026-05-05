"""
LLMBridge 配置管理模块
Configuration management module
"""

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class AccountConfig:
    """单个账号配置"""
    session_id: str = ""
    cookie: str = ""
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    )
    weight: int = 1
    enabled: bool = True
    max_concurrent: int = 3


@dataclass
class ModelConfig:
    """模型配置"""
    model_id: str = "deepseek-chat"
    display_name: str = "DeepSeek Chat"
    max_tokens: int = 4096
    temperature: float = 0.7
    top_p: float = 0.9
    supports_streaming: bool = True
    supports_function_calling: bool = False


@dataclass
class ServerConfig:
    """服务器配置"""
    host: str = "0.0.0.0"
    port: int = 9090
    api_key: str = ""
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    request_timeout: int = 120
    max_retries: int = 3
    retry_delay: float = 1.0
    log_level: str = "INFO"
    db_path: str = "llmbridge.db"


@dataclass
class RateLimitConfig:
    """速率限制配置"""
    requests_per_minute: int = 20
    tokens_per_minute: int = 100000
    enabled: bool = True


@dataclass
class Config:
    """全局配置"""
    server: ServerConfig = field(default_factory=ServerConfig)
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    accounts: Dict[str, List[AccountConfig]] = field(default_factory=dict)
    models: Dict[str, ModelConfig] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str) -> "Config":
        """从JSON文件加载配置"""
        if not os.path.exists(path):
            return cls()

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        config = cls()

        # 解析服务器配置
        if "server" in data:
            s = data["server"]
            config.server = ServerConfig(
                host=s.get("host", "0.0.0.0"),
                port=s.get("port", 9090),
                api_key=s.get("api_key", ""),
                cors_origins=s.get("cors_origins", ["*"]),
                request_timeout=s.get("request_timeout", 120),
                max_retries=s.get("max_retries", 3),
                retry_delay=s.get("retry_delay", 1.0),
                log_level=s.get("log_level", "INFO"),
                db_path=s.get("db_path", "llmbridge.db"),
            )

        # 解析速率限制
        if "rate_limit" in data:
            r = data["rate_limit"]
            config.rate_limit = RateLimitConfig(
                requests_per_minute=r.get("requests_per_minute", 20),
                tokens_per_minute=r.get("tokens_per_minute", 100000),
                enabled=r.get("enabled", True),
            )

        # 解析账号配置
        if "accounts" in data:
            for provider, accounts in data["accounts"].items():
                config.accounts[provider] = []
                for acc in accounts:
                    config.accounts[provider].append(AccountConfig(
                        session_id=acc.get("session_id", ""),
                        cookie=acc.get("cookie", ""),
                        user_agent=acc.get("user_agent", AccountConfig.user_agent),
                        weight=acc.get("weight", 1),
                        enabled=acc.get("enabled", True),
                        max_concurrent=acc.get("max_concurrent", 3),
                    ))

        # 解析模型配置
        if "models" in data:
            for model_id, model_data in data["models"].items():
                config.models[model_id] = ModelConfig(
                    model_id=model_id,
                    display_name=model_data.get("display_name", model_id),
                    max_tokens=model_data.get("max_tokens", 4096),
                    temperature=model_data.get("temperature", 0.7),
                    top_p=model_data.get("top_p", 0.9),
                    supports_streaming=model_data.get("supports_streaming", True),
                    supports_function_calling=model_data.get(
                        "supports_function_calling", False
                    ),
                )

        return config

    def to_file(self, path: str) -> None:
        """保存配置到JSON文件"""
        data = {
            "server": {
                "host": self.server.host,
                "port": self.server.port,
                "api_key": self.server.api_key,
                "cors_origins": self.server.cors_origins,
                "request_timeout": self.server.request_timeout,
                "max_retries": self.server.max_retries,
                "retry_delay": self.server.retry_delay,
                "log_level": self.server.log_level,
                "db_path": self.server.db_path,
            },
            "rate_limit": {
                "requests_per_minute": self.rate_limit.requests_per_minute,
                "tokens_per_minute": self.rate_limit.tokens_per_minute,
                "enabled": self.rate_limit.enabled,
            },
            "accounts": {},
            "models": {},
        }

        for provider, accounts in self.accounts.items():
            data["accounts"][provider] = [
                {
                    "session_id": a.session_id,
                    "cookie": a.cookie,
                    "user_agent": a.user_agent,
                    "weight": a.weight,
                    "enabled": a.enabled,
                    "max_concurrent": a.max_concurrent,
                }
                for a in accounts
            ]

        for model_id, model in self.models.items():
            data["models"][model_id] = {
                "display_name": model.display_name,
                "max_tokens": model.max_tokens,
                "temperature": model.temperature,
                "top_p": model.top_p,
                "supports_streaming": model.supports_streaming,
                "supports_function_calling": model.supports_function_calling,
            }

        os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_enabled_accounts(self, provider: str) -> List[AccountConfig]:
        """获取指定provider的已启用账号列表"""
        return [a for a in self.accounts.get(provider, []) if a.enabled]

    def get_model_config(self, model_id: str) -> Optional[ModelConfig]:
        """获取模型配置"""
        return self.models.get(model_id)
