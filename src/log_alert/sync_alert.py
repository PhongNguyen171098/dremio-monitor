"""
Alert Systems — sends structured notifications to Lark (Feishu) via webhook.
Supports ERROR / WARNING / SUCCESSFULLY levels with color-coded card messages.
"""
import os
import requests
from dotenv import load_dotenv
from src.log_alert.sync_log import LogSystems

load_dotenv()

webhook_url = os.getenv("LARK_WEBHOOK_URL")


class AlertSystems:
    """
    Sends formatted alert messages to a Lark bot via incoming webhook.

    Supports three severity levels:
        - SUCCESSFULLY → green card
        - WARNING      → orange card
        - ERROR        → red card

    Usage:
        alert = AlertSystems()
        alert.send_lark_message(
            level="ERROR",
            app="Dremio Monitor",
            module="🩺 Reflection Doctor",
            message="3 reflections failed"
        )
    """

    LEVEL_MAP = {
        "SUCCESSFULLY": {"icon": "✅ SUCCESSFULLY", "template": "green"},
        "WARNING":      {"icon": "⚠️ WARNING",       "template": "orange"},
        "ERROR":        {"icon": "❌ ERROR",          "template": "red"},
    }

    def __init__(self):
        self.log = LogSystems()

    def send_lark_message(self, level: str, app: str, module: str, message: str):
        """
        Send a color-coded card message to Lark.

        Args:
            level:   Severity — 'ERROR', 'WARNING', or 'SUCCESSFULLY'
            app:     Application name shown in card header
            module:  Module or component name shown in body
            message: Message body (supports Lark Markdown)
        """
        try:
            level_info = self.LEVEL_MAP.get(level.upper(), self.LEVEL_MAP["ERROR"])
            icon = level_info["icon"]
            template_color = level_info["template"]

            body_md = (
                f"**MODULE:** {module}\n"
                f"**MESSAGE:** {message}"
            )

            data = {
                "msg_type": "interactive",
                "card": {
                    "header": {
                        "template": template_color,
                        "title": {
                            "content": f"{icon}: {app}",
                            "tag": "plain_text"
                        }
                    },
                    "elements": [{
                        "tag": "div",
                        "text": {
                            "tag": "lark_md",
                            "content": body_md
                        }
                    }]
                }
            }

            response = requests.post(
                webhook_url,
                json=data,
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()

        except requests.exceptions.RequestException as e:
            self.log.log_message(
                level="ERROR",
                app="LARK_ALERTS",
                message=f"Failed to send Lark message: {e}"
            )
