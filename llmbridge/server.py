"""
LLMBridge Web服务器 - OpenAI兼容API网关
Web server with OpenAI-compatible API endpoints
"""

import json
import time
import traceback
from typing import Any, Dict, Optional

from flask import Flask, Response, jsonify, request, stream_with_context

from .core.config import Config
from .core.database import Database
from .core.balancer import LoadBalancer
from .core.ratelimit import RateLimiter
from .adapters.base import ChatRequest, Message
from .adapters.registry import registry
from .utils.helpers import Timer, generate_api_key, mask_sensitive
from .utils.logger import logger, setup_logger


class LLMBridgeServer:
    """LLMBridge Web服务器"""

    def __init__(self, config: Config):
        self.config = config
        self.db = Database(config.server.db_path)
        self.balancer = LoadBalancer()
        self.rate_limiter = RateLimiter(
            requests_per_minute=config.rate_limit.requests_per_minute,
            tokens_per_minute=config.rate_limit.tokens_per_minute,
            enabled=config.rate_limit.enabled,
        )
        self.logger = setup_logger(
            level=config.server.log_level,
        )

        # 注册所有provider的账号
        for provider, accounts in config.accounts.items():
            self.balancer.register_provider(provider, accounts)
            self.logger.info(
                f"已注册provider [{provider}]，共 {len(accounts)} 个账号"
            )

        # 创建Flask应用
        self.app = Flask(__name__)
        self.app.config["JSON_AS_ASCII"] = False
        self._setup_routes()

    def _check_api_key(self) -> bool:
        """验证API Key"""
        if not self.config.server.api_key:
            return True

        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            key = auth[7:]
            return key == self.config.server.api_key

        # 也支持通过查询参数传递
        key = request.args.get("key", "")
        return key == self.config.server.api_key

    def _get_client_ip(self) -> str:
        """获取客户端IP"""
        if request.headers.get("X-Forwarded-For"):
            return request.headers["X-Forwarded-For"].split(",")[0].strip()
        if request.headers.get("X-Real-IP"):
            return request.headers["X-Real-IP"]
        return request.remote_addr or "unknown"

    def _get_provider_from_model(self, model: str) -> str:
        """根据模型名推断provider"""
        model_lower = model.lower()
        if "deepseek" in model_lower:
            return "deepseek"
        # 默认使用deepseek
        return "deepseek"

    def _setup_routes(self) -> None:
        """设置路由"""

        @self.app.before_request
        def before_request():
            if not self._check_api_key():
                return jsonify({
                    "error": {
                        "message": "Invalid API key",
                        "type": "authentication_error",
                        "code": "invalid_api_key",
                    }
                }), 401

        # ===== OpenAI兼容API端点 =====

        @self.app.route("/v1/models", methods=["GET"])
        def list_models():
            """列出可用模型"""
            models = []
            for model_id, model_config in self.config.models.items():
                models.append({
                    "id": model_id,
                    "object": "model",
                    "created": int(time.time()),
                    "owned_by": "llmbridge",
                    "permission": [],
                    "root": model_id,
                    "parent": None,
                })

            # 添加适配器支持的模型
            for adapter_name in registry.list_adapters():
                adapter_class = registry.get(adapter_name)
                if adapter_class and hasattr(adapter_class, "supported_models"):
                    for model_id in adapter_class.supported_models:
                        if not any(m["id"] == model_id for m in models):
                            models.append({
                                "id": model_id,
                                "object": "model",
                                "created": int(time.time()),
                                "owned_by": adapter_name,
                                "permission": [],
                                "root": model_id,
                                "parent": None,
                            })

            return jsonify({
                "object": "list",
                "data": models,
            })

        @self.app.route("/v1/chat/completions", methods=["POST"])
        def chat_completions():
            """聊天补全API"""
            try:
                data = request.get_json(force=True)
                if not data:
                    return jsonify({
                        "error": {
                            "message": "Request body must be JSON",
                            "type": "invalid_request_error",
                        }
                    }), 400

                # 解析请求
                model = data.get("model", "deepseek-chat")
                messages_data = data.get("messages", [])
                stream = data.get("stream", False)

                if not messages_data:
                    return jsonify({
                        "error": {
                            "message": "Messages are required",
                            "type": "invalid_request_error",
                        }
                    }), 400

                # 转换消息格式
                messages = []
                for msg in messages_data:
                    messages.append(Message(
                        role=msg.get("role", "user"),
                        content=msg.get("content", ""),
                        name=msg.get("name"),
                        tool_calls=msg.get("tool_calls"),
                        tool_call_id=msg.get("tool_call_id"),
                    ))

                chat_req = ChatRequest(
                    model=model,
                    messages=messages,
                    temperature=data.get("temperature", 0.7),
                    top_p=data.get("top_p", 0.9),
                    max_tokens=data.get("max_tokens", 4096),
                    stream=stream,
                    stop=data.get("stop"),
                    tools=data.get("tools"),
                    tool_choice=data.get("tool_choice"),
                )

                # 速率限制检查
                client_ip = self._get_client_ip()
                if not self.rate_limiter.check_request(client_ip):
                    return jsonify({
                        "error": {
                            "message": "Rate limit exceeded",
                            "type": "rate_limit_error",
                            "code": "rate_limit_exceeded",
                        }
                    }), 429

                # 获取provider和账号
                provider = self._get_provider_from_model(model)
                result = self.balancer.acquire_account(provider)

                if not result:
                    return jsonify({
                        "error": {
                            "message": f"No available account for provider: {provider}",
                            "type": "server_error",
                            "code": "no_available_account",
                        }
                    }), 503

                account_index, account_state = result
                self.rate_limiter.record_request(client_ip)

                if stream:
                    return self._handle_stream(
                        chat_req, provider, account_index, account_state, client_ip
                    )
                else:
                    return self._handle_chat(
                        chat_req, provider, account_index, account_state, client_ip
                    )

            except Exception as e:
                self.logger.error(f"Chat completions error: {e}\n{traceback.format_exc()}")
                return jsonify({
                    "error": {
                        "message": str(e),
                        "type": "server_error",
                    }
                }), 500

        @self.app.route("/v1/dashboard/stats", methods=["GET"])
        def dashboard_stats():
            """仪表盘统计"""
            summary = self.db.get_summary_stats()
            balancer_stats = self.balancer.get_stats()
            recent_logs = self.db.get_recent_logs(limit=20)
            daily_stats = self.db.get_daily_stats(days=7)

            return jsonify({
                "summary": summary,
                "balancer": balancer_stats,
                "recent_logs": recent_logs,
                "daily_stats": daily_stats,
            })

        @self.app.route("/v1/dashboard/accounts", methods=["GET"])
        def dashboard_accounts():
            """账号状态"""
            provider = request.args.get("provider")
            status = self.balancer.get_all_status()
            if provider:
                status = {provider: status.get(provider, [])}
            return jsonify(status)

        @self.app.route("/v1/dashboard/reset_account", methods=["POST"])
        def reset_account():
            """重置账号状态"""
            data = request.get_json(force=True) or {}
            provider = data.get("provider", "")
            account_index = data.get("account_index", 0)

            if not provider:
                return jsonify({"error": "provider is required"}), 400

            success = self.balancer.reset_account(provider, account_index)
            if success:
                self.logger.info(f"已重置账号 [{provider}] #{account_index}")
                return jsonify({"message": "Account reset successfully"})
            return jsonify({"error": "Account not found"}), 404

        @self.app.route("/v1/dashboard/rate_limit", methods=["GET"])
        def rate_limit_status():
            """速率限制状态"""
            client_ip = request.args.get("ip", "global")
            usage = self.rate_limiter.get_usage(client_ip)
            return jsonify(usage)

        # ===== 健康检查 =====

        @self.app.route("/health", methods=["GET"])
        def health_check():
            """健康检查"""
            return jsonify({
                "status": "healthy",
                "version": "1.0.0",
                "uptime": time.time(),
            })

        @self.app.route("/", methods=["GET"])
        def index():
            """首页"""
            return jsonify({
                "name": "LLMBridge",
                "version": "1.0.0",
                "description": "Lightweight Multi-Model LLM API Unified Gateway",
                "endpoints": {
                    "chat": "POST /v1/chat/completions",
                    "models": "GET /v1/models",
                    "dashboard": "GET /v1/dashboard/stats",
                    "accounts": "GET /v1/dashboard/accounts",
                    "health": "GET /health",
                },
            })

    def _handle_chat(
        self,
        chat_req: ChatRequest,
        provider: str,
        account_index: int,
        account_state,
        client_ip: str,
    ) -> Response:
        """处理非流式请求"""
        with Timer() as timer:
            try:
                adapter = registry.create_adapter(
                    provider=provider,
                    account=account_state.config,
                    model_config=self.config.get_model_config(chat_req.model),
                    timeout=self.config.server.request_timeout,
                )

                if not adapter:
                    self.balancer.release_account(
                        provider, account_index, False, 0, "No adapter found"
                    )
                    return jsonify({
                        "error": {
                            "message": f"No adapter for provider: {provider}",
                            "type": "server_error",
                        }
                    }), 500

                response = adapter.chat(chat_req)
                response_dict = response.to_openai_dict()

                # 记录日志
                self.db.log_request(
                    provider=provider,
                    model=chat_req.model,
                    account_index=account_index,
                    request_id=response.id,
                    prompt_tokens=response.usage.get("prompt_tokens", 0),
                    completion_tokens=response.usage.get("completion_tokens", 0),
                    latency_ms=timer.elapsed_ms,
                    status="success",
                    ip_address=client_ip,
                    stream=False,
                )

                # 释放账号
                self.balancer.release_account(
                    provider, account_index, True, timer.elapsed_ms
                )

                self.logger.info(
                    f"✅ [{provider}] {chat_req.model} | "
                    f"{timer.elapsed_ms:.0f}ms | "
                    f"tokens: {response.usage.get('total_tokens', 0)}"
                )

                return jsonify(response_dict)

            except Exception as e:
                self.balancer.release_account(
                    provider, account_index, False, timer.elapsed_ms, str(e)
                )
                self.db.log_request(
                    provider=provider,
                    model=chat_req.model,
                    account_index=account_index,
                    request_id=None,
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=timer.elapsed_ms,
                    status="error",
                    error_message=str(e),
                    ip_address=client_ip,
                    stream=False,
                )

                self.logger.error(
                    f"❌ [{provider}] {chat_req.model} | "
                    f"{timer.elapsed_ms:.0f}ms | {str(e)}"
                )

                return jsonify({
                    "error": {
                        "message": str(e),
                        "type": "server_error",
                    }
                }), 500

    def _handle_stream(
        self,
        chat_req: ChatRequest,
        provider: str,
        account_index: int,
        account_state,
        client_ip: str,
    ) -> Response:
        """处理流式请求"""
        def generate():
            total_tokens = 0
            start_time = time.time()
            req_id = None

            try:
                adapter = registry.create_adapter(
                    provider=provider,
                    account=account_state.config,
                    model_config=self.config.get_model_config(chat_req.model),
                    timeout=self.config.server.request_timeout,
                )

                if not adapter:
                    error_data = json.dumps({
                        "error": {
                            "message": f"No adapter for provider: {provider}",
                            "type": "server_error",
                        }
                    })
                    yield f"data: {error_data}\n\n"
                    return

                for chunk in adapter.chat_stream(chat_req):
                    req_id = chunk.id
                    chunk_dict = chunk.to_openai_dict()
                    yield f"data: {json.dumps(chunk_dict, ensure_ascii=False)}\n\n"

                    # 估算token
                    for choice in chunk.choices:
                        delta = choice.get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            total_tokens += len(content) // 4

                yield "data: [DONE]\n\n"

                latency_ms = (time.time() - start_time) * 1000

                self.db.log_request(
                    provider=provider,
                    model=chat_req.model,
                    account_index=account_index,
                    request_id=req_id,
                    prompt_tokens=0,
                    completion_tokens=total_tokens,
                    latency_ms=latency_ms,
                    status="success",
                    ip_address=client_ip,
                    stream=True,
                )

                self.balancer.release_account(
                    provider, account_index, True, latency_ms
                )

                self.logger.info(
                    f"✅ [{provider}] {chat_req.model} (stream) | "
                    f"{latency_ms:.0f}ms | tokens: ~{total_tokens}"
                )

            except Exception as e:
                latency_ms = (time.time() - start_time) * 1000
                error_data = json.dumps({
                    "error": {
                        "message": str(e),
                        "type": "server_error",
                    }
                })
                yield f"data: {error_data}\n\n"

                self.balancer.release_account(
                    provider, account_index, False, latency_ms, str(e)
                )

                self.db.log_request(
                    provider=provider,
                    model=chat_req.model,
                    account_index=account_index,
                    request_id=req_id,
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=latency_ms,
                    status="error",
                    error_message=str(e),
                    ip_address=client_ip,
                    stream=True,
                )

                self.logger.error(
                    f"❌ [{provider}] {chat_req.model} (stream) | "
                    f"{latency_ms:.0f}ms | {str(e)}"
                )

        return Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    def run(self, host: Optional[str] = None, port: Optional[int] = None) -> None:
        """启动服务器"""
        host = host or self.config.server.host
        port = port or self.config.server.port

        self.logger.info("=" * 50)
        self.logger.info("🚀 LLMBridge - 多模型LLM API统一网关")
        self.logger.info(f"📡 服务地址: http://{host}:{port}")
        self.logger.info(f"🔑 API Key: {'已设置' if self.config.server.api_key else '未设置(开放模式)'}")
        self.logger.info(f"📊 仪表盘: http://{host}:{port}/v1/dashboard/stats")
        self.logger.info(f"📋 模型列表: http://{host}:{port}/v1/models")
        self.logger.info("=" * 50)

        self.app.run(
            host=host,
            port=port,
            debug=False,
            threaded=True,
        )
