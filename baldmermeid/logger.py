"""Enhanced logging system with emoji support and dual output."""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from rich.console import Console
from rich.logging import RichHandler


class EmojiFormatter(logging.Formatter):
    """Custom formatter that adds emojis to log levels."""
    
    EMOJI_MAP = {
        'DEBUG': '🔍',
        'INFO': 'ℹ️',
        'WARNING': '⚠️',
        'ERROR': '❌',
        'CRITICAL': '🚨'
    }
    
    def format(self, record: logging.LogRecord) -> str:
        emoji = self.EMOJI_MAP.get(record.levelname, '📝')
        record.levelname = f"{emoji} {record.levelname}"
        return super().format(record)


def setup_logging(log_dir: Path, log_level: str = "INFO") -> logging.Logger:
    """Setup dual logging to console and file with emojis."""
    
    # Create logs directory
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Create logger
    logger = logging.getLogger("magicplan_backup")
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # File handler with emoji formatter
    log_file = log_dir / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = EmojiFormatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)
    
    # Console handler with Rich
    console_handler = RichHandler(
        console=Console(stderr=True),
        show_time=True,
        show_path=False,
        markup=True
    )
    console_handler.setLevel(getattr(logging, log_level.upper()))
    console_formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(console_formatter)
    
    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    logger.info(f"📋 Logging initialized - File: {log_file}")
    logger.info(f"🎯 Log level: {log_level}")
    
    return logger


def log_variable_state(logger: logging.Logger, variables: Dict[str, Any], context: str = "") -> None:
    """Log variable states for debugging."""
    if context:
        logger.debug(f"🔬 Variable state in {context}:")
    else:
        logger.debug("🔬 Variable state:")
    
    for name, value in variables.items():
        if isinstance(value, (str, int, float, bool, type(None))):
            logger.debug(f"   • {name} = {value}")
        elif isinstance(value, (list, tuple)):
            logger.debug(f"   • {name} = [{len(value)} items] {type(value).__name__}")
        elif isinstance(value, dict):
            logger.debug(f"   • {name} = {{{len(value)} keys}} dict")
        else:
            logger.debug(f"   • {name} = {type(value).__name__}")


def log_api_request(logger: logging.Logger, method: str, url: str, status_code: Optional[int] = None) -> None:
    """Log API request details."""
    if status_code:
        if 200 <= status_code < 300:
            logger.info(f"🌐 {method} {url} → {status_code} ✅")
        else:
            logger.warning(f"🌐 {method} {url} → {status_code} ⚠️")
    else:
        logger.debug(f"🌐 Making {method} request to {url}")


def log_progress(logger: logging.Logger, current: int, total: int, item_type: str) -> None:
    """Log progress information."""
    percentage = (current / total * 100) if total > 0 else 0
    logger.info(f"📊 Progress: {current}/{total} {item_type} ({percentage:.1f}%)")


def log_file_operation(logger: logging.Logger, operation: str, file_path: Path, success: bool = True) -> None:
    """Log file operations."""
    if success:
        logger.info(f"📁 {operation}: {file_path} ✅")
    else:
        logger.error(f"📁 {operation} failed: {file_path} ❌")


def log_function_entry(logger: logging.Logger, func_name: str, **kwargs: Any) -> None:
    """Log function entry with parameters."""
    if kwargs:
        params = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        logger.debug(f"🔄 Entering {func_name}({params})")
    else:
        logger.debug(f"🔄 Entering {func_name}()")


def log_function_exit(logger: logging.Logger, func_name: str, result: Any = None) -> None:
    """Log function exit with result."""
    if result is not None:
        if isinstance(result, (list, tuple)):
            logger.debug(f"🔄 Exiting {func_name} → [{len(result)} items]")
        elif isinstance(result, dict):
            logger.debug(f"🔄 Exiting {func_name} → {{{len(result)} keys}}")
        elif isinstance(result, bool):
            emoji = "✅" if result else "❌"
            logger.debug(f"🔄 Exiting {func_name} → {result} {emoji}")
        else:
            logger.debug(f"🔄 Exiting {func_name} → {type(result).__name__}")
    else:
        logger.debug(f"🔄 Exiting {func_name}")


def log_exception(logger: logging.Logger, func_name: str, exception: Exception) -> None:
    """Log exception details."""
    logger.error(f"💥 Exception in {func_name}: {type(exception).__name__}: {exception}")
    logger.debug(f"💥 Full traceback:", exc_info=True)