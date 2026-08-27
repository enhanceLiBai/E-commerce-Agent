"""LLM 客户端封装：统一接口，底层可切换供应商（当前 DeepSeek）。"""

from langchain_deepseek import ChatDeepSeek

from ..config import get_settings

settings = get_settings()


def get_chat_model(temperature: float = 0.0) -> ChatDeepSeek:
    """返回一个已配置的 DeepSeek 聊天模型。

    意图分类、退款判断等需要确定性的场景使用 temperature=0；文案生成可调高。
    """
    kwargs: dict[str, object] = {
        "model": settings.deepseek_model,
        "temperature": temperature,
        # DeepSeek V4 默认开启 thinking mode，而 thinking mode 拒绝 tool_choice；
        # with_structured_output 底层正是强制 tool_choice，会报 400
        # "Thinking mode does not support this tool_choice"。故显式关闭 thinking。
        "extra_body": {"thinking": {"type": "disabled"}},
    }
    # 仅当显式配置了 API Key 时才传入，否则交由 SDK 读取 DEEPSEEK_API_KEY 环境变量
    if settings.deepseek_api_key:
        kwargs["api_key"] = settings.deepseek_api_key
    if settings.deepseek_base_url:
        kwargs["api_base"] = settings.deepseek_base_url
    return ChatDeepSeek(**kwargs)
