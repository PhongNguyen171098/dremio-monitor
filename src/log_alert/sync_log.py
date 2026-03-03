"""
Log Systems — lightweight console logger with timestamp and level formatting.
"""
from datetime import datetime


class LogSystems:
    """
    Simple structured console logger.

    Usage:
        log = LogSystems()
        log.log_message(level="INFO", app="Dremio Monitor", message="Started")
    """

    LEVEL_ICONS = {
        "INFO":    "ℹ️ ",
        "WARNING": "⚠️ ",
        "ERROR":   "❌",
        "DEBUG":   "🔍",
    }

    def log_message(self, level: str, app: str, message: str):
        """
        Print a structured log line to stdout.

        Args:
            level:   Log level (INFO / WARNING / ERROR / DEBUG)
            app:     Application/module name
            message: Log message content
        """
        timestamp = datetime.now().strftime("[%H:%M:%S %d/%m/%Y]")
        icon = self.LEVEL_ICONS.get(level.upper(), "📝")
        print(f"{timestamp} {icon} [{level.upper()}] [{app}] {message}")
