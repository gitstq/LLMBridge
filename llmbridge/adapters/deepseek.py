"""
LLMBridge DeepSeek适配器
DeepSeek provider adapter
"""

import json
import re
import time
import uuid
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


class DeepSeekAdapter(BaseAdapter):
    """DeepSeek适配器 - 通过Web端API实现"""

    provider_name = "deepseek"
    supported_models = ["deepseek-chat", "deepseek-reasoner"]

    BASE_URL = "https://chat.deepseek.com/api/v0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._session = requests.Session()
        self._session.headers.update(self._build_common_headers())
        if self.account.cookie:
            self._session.headers["Cookie"] = self.account.cookie

    def _build_common_headers(self) -> Dict[str, str]:
        headers = super()._build_common_headers()
        headers.update({
            "Content-Type": "application/json",
            "Origin": "https://chat.deepseek.com",
            "Referer": "https://chat.deepseek.com/",
        })
        return headers

    def _get_auth_headers(self) -> Dict[str, str]:
        """获取认证头"""
        headers = {}
        if self.account.session_id:
            headers["Authorization"] = f"Bearer {self.account.session_id}"
        return headers

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        """转换消息格式为DeepSeek API格式"""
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
        start_time = time.time()
        req_id = self._generate_id()

        payload = {
            "chat_session_id": "",
            "prompt": self._convert_messages(request.messages),
            "model": request.model,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "max_tokens": request.max_tokens,
            "stream": False,
        }

        if request.stop:
            payload["stop"] = request.stop

        headers = self._get_auth_headers()
        headers.update(self._session.headers)

        try:
            resp = self._session.post(
                f"{self.BASE_URL}/chat/completion",
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()

            # 解析响应
            choices = []
            content = ""
            if "choices" in data:
                for choice in data["choices"]:
                    msg = choice.get("message", {})
                    content = msg.get("content", "")
                    choices.append({
                        "index": choice.get("index", 0),
                        "message": {
                            "role": msg.get("role", "assistant"),
                            "content": content,
                        },
                        "finish_reason": choice.get("finish_reason", "stop"),
                    })
            elif "response" in data:
                content = data["response"]
                choices.append({
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                })

            usage = data.get("usage", {})
            prompt_tokens = usage.get("prompt_tokens", self._estimate_tokens(
                " ".join(m.content for m in request.messages)
            ))
            completion_tokens = usage.get("completion_tokens", self._estimate_tokens(content))

            return ChatResponse(
                id=req_id,
                created=self._get_timestamp(),
                model=request.model,
                choices=choices,
                usage={
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            )

        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"DeepSeek API request failed: {e}")

    def chat_stream(self, request: ChatRequest) -> Generator[StreamChunk, None, None]:
        """发送流式聊天请求"""
        req_id = self._generate_id()

        payload = {
            "chat_session_id": "",
            "prompt": self._convert_messages(request.messages),
            "model": request.model,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "max_tokens": request.max_tokens,
            "stream": True,
        }

        if request.stop:
            payload["stop"] = request.stop

        headers = self._get_auth_headers()
        headers.update(self._session.headers)

        try:
            resp = self._session.post(
                f"{self.BASE_URL}/chat/completion",
                json=payload,
                headers=headers,
                timeout=self.timeout,
                stream=True,
            )
            resp.raise_for_status()

            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue

                # 解析SSE数据
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        # 发送结束标记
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
                        choices = []
                        for choice in data.get("choices", []):
                            delta = choice.get("delta", {})
                            choices.append({
                                "index": choice.get("index", 0),
                                "delta": delta,
                                "finish_reason": choice.get("finish_reason"),
                            })

                        yield StreamChunk(
                            id=req_id,
                            created=self._get_timestamp(),
                            model=request.model,
                            choices=choices,
                        )
                    except json.JSONDecodeError:
                        continue

        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"DeepSeek stream request failed: {e}")

    def list_models(self) -> List[Dict[str, str]]:
        """列出可用模型"""
        return [
            {"id": "deepseek-chat", "object": "model", "owned_by": "deepseek"},
            {"id": "deepseek-reasoner", "object": "model", "owned_by": "deepseek"},
        ]
