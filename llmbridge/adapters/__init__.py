"""
LLMBridge 适配器模块
Adapters module
"""

from .base import BaseAdapter, ChatRequest, ChatResponse, Message, StreamChunk
from .deepseek import DeepSeekAdapter
from .openai_compatible import OpenAICompatibleAdapter
from .registry import AdapterRegistry, registry

__all__ = [
    "BaseAdapter",
    "ChatRequest",
    "ChatResponse",
    "Message",
    "StreamChunk",
    "DeepSeekAdapter",
    "OpenAICompatibleAdapter",
    "AdapterRegistry",
    "registry",
]
