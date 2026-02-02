import logging
import sys
from typing import Any
import structlog
from structlog.types import EventDict, Processor

def add_log_level(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    if method_name == 'warn':
        method_name = 'warning'
    event_dict['level'] = method_name.upper()
    return event_dict

def setup_logging(log_level: str='INFO') -> None:
    logging.basicConfig(format='%(message)s', stream=sys.stdout, level=getattr(logging, log_level.upper()))
    structlog.configure(processors=[structlog.contextvars.merge_contextvars, structlog.processors.add_log_level, structlog.processors.StackInfoRenderer(), structlog.processors.format_exc_info, structlog.processors.TimeStamper(fmt='iso'), structlog.processors.JSONRenderer()], wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, log_level.upper())), context_class=dict, logger_factory=structlog.PrintLoggerFactory(), cache_logger_on_first_use=True)

def get_logger(name: str) -> structlog.BoundLogger:
    return structlog.get_logger(name)