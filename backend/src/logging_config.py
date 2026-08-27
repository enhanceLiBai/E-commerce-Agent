"""结构化日志与敏感信息脱敏（FR-011：日志不得出现明文敏感数据）。"""

import logging
import re

_SENSITIVE_PATTERN = re.compile(
    r"(?i)(password|passwd|token|secret|api[_-]?key|authorization)\s*[:=]\s*"
    r"(\"[^\"]*\"|'[^']*'|\S+)"
)


def _redact(text: str) -> str:
    """把敏感键值对中的值替换为 ***。"""
    return _SENSITIVE_PATTERN.sub(r"\1=***", text)


class RedactFilter(logging.Filter):
    """日志过滤器：对消息体做脱敏，并清空 args 以防二次格式化泄露。"""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.msg = _redact(record.getMessage())
        except Exception:  # noqa: BLE001 - 脱敏失败不影响日志
            pass
        record.args = ()
        return True


def setup_logging(level: int = logging.INFO) -> None:
    """配置根日志器：控制台输出 + 脱敏过滤器。"""
    root = logging.getLogger()
    root.setLevel(level)
    if any(isinstance(h, RedactFilter) for h in root.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    handler.addFilter(RedactFilter())
    root.addHandler(handler)
