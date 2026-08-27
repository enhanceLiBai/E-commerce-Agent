"""意图识别：LLM 分类到 Intent 枚举。"""

import logging

from langchain_core.messages import BaseMessage, SystemMessage
from pydantic import BaseModel

from .llm import get_chat_model
from .prompts import INTENT_CLASSIFY_SYSTEM
from .state import Intent

logger = logging.getLogger(__name__)


class IntentResult(BaseModel):
    """LLM 结构化输出的意图结果。"""

    intent: Intent
    query: str = ""  # 指代消解后的完整查询（供检索类工具使用）


async def classify_intent(messages: list[BaseMessage]) -> IntentResult:
    """结合对话历史理解意图并做指代消解；任何失败兜底 fallback，保证链路不中断。"""
    try:
        llm = get_chat_model(temperature=0.0).with_structured_output(IntentResult)
        result = await llm.ainvoke(
            [SystemMessage(content=INTENT_CLASSIFY_SYSTEM), *messages]
        )
        if isinstance(result, IntentResult) and result.intent in Intent:
            return result
    except Exception:  # noqa: BLE001 - 意图分类失败不应中断对话
        logger.exception("意图分类失败，兜底 fallback")
    return IntentResult(intent=Intent.FALLBACK, query="")
