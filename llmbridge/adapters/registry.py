"""
LLMBridge 适配器管理器
Adapter registry and factory
"""

from typing import Dict, List, Optional, Type

from .base import BaseAdapter
from .deepseek import DeepSeekAdapter
from .openai_compatible import OpenAICompatibleAdapter
from ..core.config import AccountConfig, ModelConfig


class AdapterRegistry:
    """适配器注册表"""

    def __init__(self):
        self._adapters: Dict[str, Type[BaseAdapter]] = {
            "deepseek": DeepSeekAdapter,
            "openai_compatible": OpenAICompatibleAdapter,
        }

    def register(self, name: str, adapter_class: Type[BaseAdapter]) -> None:
        """注册新的适配器"""
        self._adapters[name] = adapter_class

    def get(self, name: str) -> Optional[Type[BaseAdapter]]:
        """获取适配器类"""
        return self._adapters.get(name)

    def list_adapters(self) -> List[str]:
        """列出所有已注册的适配器"""
        return list(self._adapters.keys())

    def create_adapter(
        self,
        provider: str,
        account: AccountConfig,
        model_config: Optional[ModelConfig] = None,
        timeout: int = 120,
        **kwargs,
    ) -> Optional[BaseAdapter]:
        """创建适配器实例"""
        adapter_class = self.get(provider)
        if not adapter_class:
            return None

        if provider == "openai_compatible":
            return adapter_class(
                account=account,
                model_config=model_config,
                timeout=timeout,
                base_url=kwargs.get("base_url", ""),
                api_key=kwargs.get("api_key", ""),
                default_model=kwargs.get("default_model", "gpt-3.5-turbo"),
            )

        return adapter_class(
            account=account,
            model_config=model_config,
            timeout=timeout,
        )


# 全局适配器注册表
registry = AdapterRegistry()
