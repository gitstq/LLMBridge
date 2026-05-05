"""
LLMBridge OpenAI兼容适配器 - 通用适配器
OpenAI-compatible adapter for generic API endpoints
"""

import json
import time
from typing import Any, Dict, Generator, List, Optional

import requests

from .base import (
    BaseAdapter,
    ChatRequest,
    ChatResponse,
    Message,
    StreamChunk,
)
from ..core.config import AccountConfig, ModelConfig


class OpenAICompatibleAdapter(BaseAdapter):
    """OpenAI兼容适配器 - 支持任何OpenAI格式API"""

    provider_name = "openai_compatible"
    supported_models = []  # 动态获取

    def __init__(
        self,
        account: AccountConfig,
        model_config: Optional[ModelConfig] = None,
        timeout: int = 120,
        base_url: str = "",
        api_key: str = "",
        default_model: str = "gpt-3.5-turbo",
    ):
        super().__init__(account, model_config, timeout)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or account.session_id
        self.default_model = default_model
        self._session = requests.Session()
        self._session.headers.update({
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        })

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        """转换消息格式"""
        result = []
        for msg in messages:
            item: Dict[str, Any] = {"role": msg.role, "content": msg.content}
            if msg.name:
                item["name"] = msg.name
            if msg.tool_calls:
                item["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                item["tool_call_id"] = msg.tool_call_id
            result.append(item)
        return result

    def chat(self, request: ChatRequest) -> ChatResponse:
        """发送聊天请求"""
        req_id = self._generate_id()

        payload: Dict[str, Any] = {
            "model": request.model or self.default_model,
            "messages": self._convert_messages(request.messages),
            "temperature": request.temperature,
            "top_p": request.top_p,
            "max_tokens": request.max_tokens,
            "stream": False,
        }

        if request.stop:
            payload["stop"] = request.stop
        if request.tools:
            payload["tools"] = request.tools
        if request.tool_choice:
            payload["tool_choice"] = request.tool_choice

        try:
            resp = self._session.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()

            return ChatResponse(
                id=data.get("id", req_id),
                created=data.get("created", self._get_timestamp()),
                model=data.get("model", request.model),
                choices=data.get("choices", []),
                usage=data.get("usage", {}),
            )

        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"API request failed: {e}")

    def chat_stream(self, request: ChatRequest) -> Generator[StreamChunk, None, None]:
        """发送流式聊天请求"""
        req_id = self._generate_id()

        payload: Dict[str, Any] = {
            "model": request.model or self.default_model,
            "messages": self._convert_messages(request.messages),
            "temperature": request.temperature,
            "top_p": request.top_p,
            "max_tokens": request.max_tokens,
            "stream": True,
        }

        if request.stop:
            payload["stop"] = request.stop

        try:
            resp = self._session.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                timeout=self.timeout,
                stream=True,
            )
            resp.raise_for_status()

            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue

                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        yield StreamChunk(
                            id=req_id,
                            created=self._get_timestamp(),
                            model=request.model,
                            choices=[{
                                "index": 0,
                                "delta": {},
                                "finish_reason": "stop",
                            }],
                        )
                        break

                    try:
                        data = json.loads(data_str)
                        yield StreamChunk(
                            id=data.get("id", req_id),
                            created=data.get("created", self._get_timestamp()),
                            model=data.get("model", request.model),
                            choices=data.get("choices", []),
                        )
                    except json.JSONDecodeError:
                        continue

        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Stream request failed: {e}")

    def list_models(self) -> List[Dict[str, str]]:
        """列出可用模型"""
        try:
            resp = self._session.get(
                f"{self.base_url}/v1/models",
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("data", [])
        except requests.exceptions.RequestException:
            return [{"id": self.default_model, "object": "model", "owned_by": "custom"}]
