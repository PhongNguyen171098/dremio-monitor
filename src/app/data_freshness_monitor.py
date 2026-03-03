"""
Data Freshness Monitor — checks whether tables have been updated within expected SLA windows.
Uses a priority-based (P0/P1/P2/P3) classification system to determine staleness thresholds.
"""
import os
from datetime import datetime, timedelta
import pandas as pd

from src.log_alert.sync_alert import AlertSystems
from src.log_alert.sync_log import LogSystems
from src.data.connection import DremioConnection, QueryError, ConnectionError

alert = AlertSystems()
log = LogSystems()

FRESHNESS_MONITOR_VIEW = os.getenv("FRESHNESS_MONITOR_VIEW", '"Data Platform"."table_freshness_monitor"')

# SLA thresholds per priority tier
# P0 = must update today | P1 = within 24h | P2 = within 48h | P3 = within 72h
SLA_HOURS = {
    "P1": 24,
    "P2": 48,
    "P3": 72,
}


class DataFreshnessChecker:
    """
    Monitors data freshness by checking last_updated timestamps per table.

    Prerequisites:
        - A Dremio view/table must exist at FRESHNESS_MONITOR_VIEW
        - Required columns:
            table_name (str)   : Fully qualified table name
            last_updated (timestamp): Last update time of the table
            type (str)         : Priority tier — P0, P1, P2, or P3
            owner (str)        : Optional — team/person responsible

    SLA Rules:
        P0 — Must be updated today (same calendar date)
        P1 — Must be updated within last 24 hours
        P2 — Must be updated within last 48 hours
        P3 — Must be updated within last 72 hours
    """

    def sync_data(self):
        """Query freshness monitor view and alert on stale tables."""
        try:
            with DremioConnection() as conn:
                sql = f"SELECT * FROM {FRESHNESS_MONITOR_VIEW}"
                df, _ = conn.query_to_dataframe(sql)

                total_rows = len(df)
                log.log_message(
                    level="INFO",
                    app="Data Freshness Monitor",
                    message=f"total_tables_monitored={total_rows}"
                )

                if total_rows == 0:
                    alert.send_lark_message(
                        level="SUCCESSFULLY",
                        app="Data Freshness Monitor",
                        module="🩺 Table Freshness Doctor",
                        message="No tables registered for freshness monitoring."
                    )
                    return

                df["last_updated"] = pd.to_datetime(df["last_updated"], errors="coerce")
                now = datetime.now()
                today = now.date()

                # Apply SLA conditions per priority tier (using SLA_HOURS config)
                cond_p0 = (df["type"] == "P0") & (df["last_updated"].dt.date < today)
                cond_p1 = (df["type"] == "P1") & (df["last_updated"] < (now - timedelta(hours=SLA_HOURS["P1"])))
                cond_p2 = (df["type"] == "P2") & (df["last_updated"] < (now - timedelta(hours=SLA_HOURS["P2"])))
                cond_p3 = (df["type"] == "P3") & (df["last_updated"] < (now - timedelta(hours=SLA_HOURS["P3"])))
                cond_null = df["last_updated"].isna()

                df_alert = df[cond_p0 | cond_p1 | cond_p2 | cond_p3 | cond_null].copy()
                alert_count = len(df_alert)

                if alert_count == 0:
                    alert.send_lark_message(
                        level="SUCCESSFULLY",
                        app="Data Freshness Monitor",
                        module="🩺 Table Freshness Doctor",
                        message="🟢 All tables are fresh and within SLA!"
                    )
                else:
                    preview = (
                        df_alert
                        .sort_values("last_updated", na_position="first")
                        .head(20)
                        .to_dict(orient="records")
                    )
                    lines = "\n".join([
                        f"- [{r.get('type','?')}] {r['table_name']} | last_updated: {r['last_updated']}"
                        for r in preview
                    ])

                    log.log_message(
                        level="WARNING",
                        app="Data Freshness Monitor",
                        message=f"{alert_count} tables breached SLA:\n{lines}"
                    )
                    alert.send_lark_message(
                        level="WARNING",
                        app="Data Freshness Monitor",
                        module="🩺 Table Freshness Doctor",
                        message=(
                            f"🚨 {alert_count} table(s) have not been updated within SLA:\n{lines}"
                        )
                    )

        except (QueryError, ConnectionError) as e:
            log.log_message(level="ERROR", app="Data Freshness Monitor", message=f"error: {e}")
            alert.send_lark_message(
                level="ERROR",
                app="Data Freshness Monitor",
                module="🩺 Table Freshness Doctor",
                message=f"⚠️ error: {e}"
            )
