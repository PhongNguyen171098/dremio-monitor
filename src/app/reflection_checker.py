"""
Reflection Checker — monitors Dremio reflection health.
Queries a pre-built view in Dremio and alerts via Lark if any reflection is broken.
"""
import os
from src.log_alert.sync_alert import AlertSystems
from src.log_alert.sync_log import LogSystems
from src.data.connection import DremioConnection, QueryError, ConnectionError
import pandas as pd

alert = AlertSystems()
log = LogSystems()

# Read from env instead of hardcoding
REFLECTION_MONITOR_VIEW = os.getenv("REFLECTION_MONITOR_VIEW", '"Data Platform"."reflection_monitor"')

class ReflectionChecker:
    """
    Checks for broken/stale Dremio reflections by querying a monitor view.

    The monitor view should expose rows only when reflections have issues.
    Expected columns: reflection_id, reflection_name, status, dataset_name, last_refreshed_at
    """

    def sync_data(self):
        """Main entry point — query reflection monitor view and send alert if needed."""
        try:
            with DremioConnection() as conn:
                sql = f'SELECT * FROM {REFLECTION_MONITOR_VIEW}'
                df, _ = conn.query_to_dataframe(sql)

                rows_count = len(df)
                log.log_message(
                    level="INFO",
                    app="Dremio Monitor",
                    message=f"reflection_errors_found={rows_count}"
                )

                if rows_count == 0:
                    alert.send_lark_message(
                        level="SUCCESSFULLY",
                        app="Dremio Monitor",
                        module="🩺 Reflection Doctor",
                        message="🧠 All reflections are healthy!"
                    )
                    return

                # Build alert message from available columns
                list_cols = [c for c in ["reflection_id", "status", "dataset_name"] if c in df.columns]
                subset = df[list_cols].head(20).to_dict(orient="records")

                lines = "\n".join([
                    f"- reflection_id={r.get('reflection_id')} | status={r.get('status')} | dataset={r.get('dataset_name', 'N/A')}"
                    for r in subset
                ])

                log.log_message(
                    level="ERROR",
                    app="Dremio Monitor",
                    message=f"{rows_count} reflection errors detected:\n{lines}"
                )

                alert.send_lark_message(
                    level="ERROR",
                    app="Dremio Monitor",
                    module="🩺 Reflection Doctor",
                    message=f"🚨 {rows_count} reflection(s) have issues:\n{lines}"
                )

        except (QueryError, ConnectionError) as e:
            log.log_message(level="ERROR", app="Dremio Monitor", message=f"error: {e}")
            alert.send_lark_message(
                level="ERROR",
                app="Dremio Monitor",
                module="🩺 Reflection Doctor",
                message=f"⚠️ Connection/Query error: {e}"
            )
