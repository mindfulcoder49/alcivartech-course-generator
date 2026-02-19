import logging
import logging.handlers
import json
import os
from datetime import datetime, timezone

from app.core.config import settings


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        if hasattr(record, "extra"):
            log_entry.update(record.extra)
        return json.dumps(log_entry)


def setup_logging():
    os.makedirs(settings.log_dir, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    root_logger.addHandler(console_handler)

    # App log file (rotating)
    app_handler = logging.handlers.RotatingFileHandler(
        os.path.join(settings.log_dir, "app.log"),
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
    )
    app_handler.setFormatter(JSONFormatter())
    root_logger.addHandler(app_handler)

    # Agent log file (rotating)
    agent_logger = logging.getLogger("agents")
    agent_handler = logging.handlers.RotatingFileHandler(
        os.path.join(settings.log_dir, "agents.log"),
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
    )
    agent_handler.setFormatter(JSONFormatter())
    agent_logger.addHandler(agent_handler)
    agent_logger.propagate = False

    # Suppress noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
