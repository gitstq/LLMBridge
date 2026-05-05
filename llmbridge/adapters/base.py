"""
LLMBridge 适配器基类
Base adapter class for LLM providers
"""

import abc
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Generator, List, Optional

from ..core.config import AccountConfig, ModelConfig


@dataclass
class Message:
    """聊天消息"""
    role: str  # system, user, assistant, tool
    content: str
    name: Optional[str] = None
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None


@dataclass
class ChatRequest:
    """聊天请求"""
    model: str
    messages: List[Message]
    temperature: float = 0.7
    top_p: float = 0.9
    max_tokens: int = 4096
    stream: bool = False
    stop: Optional[List[str]] = None
    tools: Optional[List[Dict]] = None
    tool_choice: Optional[str] = None
    request_id: Optional[str] = None
    user: Optional[str] = None


@dataclass
class ChatResponse:
    """聊天响应"""
    id: str
    object: str = "chat.completion"
    created: int = 0
    model: str = ""
    choices: List[Dict] = field(default_factory=list)
    usage: Dict[str, int] = field(default_factory=dict)

    def to_openai_dict(self) -> Dict[str, Any]:
        """转换为OpenAI兼容格式"""
        return {
            "id": self.id,
            "object": self.object,
            "created": self.created,
            "model": self.model,
            "choices": self.choices,
            "usage": self.usage,
        }


@dataclass
class StreamChunk:
    """流式响应块"""
    id: str
    object: str = "chat.completion.chunk"
    created: int = 0
    model: str = ""
    choices: List[Dict] = field(default_factory=list)

    def to_openai_dict(self) -> Dict[str, Any]:
        """转换为OpenAI兼容格式"""
        return {
            "id": self.id,
            "object": self.object,
            "created": self.created,
            "model": self.model,
            "choices": self.choices,
        }


class BaseAdapter(abc.ABC):
    """LLM适配器基类"""

    provider_name: str = "base"
    supported_models: List[str] = []

    def __init__(
        self,
        account: AccountConfig,
        model_config: Optional[ModelConfig] = None,
        timeout: int = 120,
    ):
        self.account = account
        self.model_config = model_config
        self.timeout = timeout

    @abc.abstractmethod
    def chat(self, request: ChatRequest) -> ChatResponse:
        """发送聊天请求"""
        pass

    @abc.abstractmethod
    def chat_stream(self, request: ChatRequest) -> Generator[StreamChunk, None, None]:
        """发送流式聊天请求"""
        pass

    @abc.abstractmethod
    def list_models(self) -> List[Dict[str, str]]:
        """列出可用模型"""
        pass

    def _generate_id(self, prefix: str = "chatcmpl") -> str:
        """生成请求ID"""
        import uuid
        return f"{prefix}-{uuid.uuid4().hex[:12]}"

    def _get_timestamp(self) -> int:
        """获取当前时间戳"""
        return int(time.time())

    def _build_common_headers(self) -> Dict[str, str]:
        """构建通用请求头"""
        return {
            "User-Agent": self.account.user_agent,
            "Accept": "application/json, text/event-stream",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def _estimate_tokens(self, text: str) -> int:
        """粗略估算token数量（约4字符=1token）"""
        return max(1, len(text) // 4)
