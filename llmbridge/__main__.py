#!/usr/bin/env python3
"""
LLMBridge - 轻量级多模型LLM API统一网关
命令行入口
"""

import argparse
import json
import os
import sys

# 确保项目根目录在Python路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(
        description="LLMBridge - 轻量级多模型LLM API统一网关",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 使用默认配置启动
  python -m llmbridge

  # 指定配置文件
  python -m llmbridge --config ./configs/config.json

  # 指定端口和主机
  python -m llmbridge --host 127.0.0.1 --port 8080

  # 生成默认配置文件
  python -m llmbridge --init-config

  # 生成API Key
  python -m llmbridge --generate-key
        """,
    )

    parser.add_argument(
        "--config", "-c",
        type=str,
        default="configs/config.json",
        help="配置文件路径 (默认: configs/config.json)",
    )
    parser.add_argument(
        "--host", "-H",
        type=str,
        default=None,
        help="监听地址 (默认: 0.0.0.0)",
    )
    parser.add_argument(
        "--port", "-p",
        type=int,
        default=None,
        help="监听端口 (默认: 9090)",
    )
    parser.add_argument(
        "--api-key", "-k",
        type=str,
        default=None,
        help="API密钥 (用于鉴权)",
    )
    parser.add_argument(
        "--init-config",
        action="store_true",
        help="生成默认配置文件",
    )
    parser.add_argument(
        "--generate-key",
        action="store_true",
        help="生成随机API Key",
    )
    parser.add_argument(
        "--version", "-v",
        action="version",
        version="LLMBridge v1.0.0",
    )

    args = parser.parse_args()

    # 生成API Key
    if args.generate_key:
        from llmbridge.utils.helpers import generate_api_key
        key = generate_api_key()
        print(f"🔑 Generated API Key: {key}")
        return

    # 生成默认配置
    if args.init_config:
        config_path = args.config
        os.makedirs(os.path.dirname(config_path) if os.path.dirname(config_path) else ".", exist_ok=True)

        default_config = {
            "server": {
                "host": "0.0.0.0",
                "port": 9090,
                "api_key": "",
                "cors_origins": ["*"],
                "request_timeout": 120,
                "max_retries": 3,
                "retry_delay": 1.0,
                "log_level": "INFO",
                "db_path": "llmbridge.db",
            },
            "rate_limit": {
                "requests_per_minute": 20,
                "tokens_per_minute": 100000,
                "enabled": True,
            },
            "accounts": {
                "deepseek": [
                    {
                        "session_id": "YOUR_SESSION_ID_HERE",
                        "cookie": "YOUR_COOKIE_HERE",
                        "weight": 1,
                        "enabled": True,
                        "max_concurrent": 3,
                    }
                ]
            },
            "models": {
                "deepseek-chat": {
                    "display_name": "DeepSeek Chat",
                    "max_tokens": 4096,
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "supports_streaming": True,
                    "supports_function_calling": False,
                },
                "deepseek-reasoner": {
                    "display_name": "DeepSeek Reasoner",
                    "max_tokens": 8192,
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "supports_streaming": True,
                    "supports_function_calling": False,
                },
            },
        }

        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(default_config, f, indent=2, ensure_ascii=False)

        print(f"✅ 默认配置文件已生成: {config_path}")
        print(f"📝 请编辑配置文件，填入你的账号信息后启动服务")
        return

    # 加载配置并启动服务
    from llmbridge.core.config import Config
    from llmbridge.server import LLMBridgeServer

    config = Config.from_file(args.config)

    # 命令行参数覆盖配置文件
    if args.host:
        config.server.host = args.host
    if args.port:
        config.server.port = args.port
    if args.api_key:
        config.server.api_key = args.api_key

    # 启动服务器
    server = LLMBridgeServer(config)
    server.run()


if __name__ == "__main__":
    main()
