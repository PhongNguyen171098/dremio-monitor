"""
Shop Last Order Checker — monitors whether active shops have received orders recently.
Alerts via Lark if any shop has not had an order update within the configured threshold.
"""
import os
from datetime import datetime, timedelta
import pandas as pd

from src.log_alert.sync_alert import AlertSystems
from src.log_alert.sync_log import LogSystems
from src.data.connection import DremioConnection, QueryError, ConnectionError

alert = AlertSystems()
log = LogSystems()

# Configurable via environment
INACTIVE_DAYS_THRESHOLD = int(os.getenv("SHOP_INACTIVE_DAYS_THRESHOLD", "30"))
SHOP_ORDER_VIEW = os.getenv("SHOP_ORDER_VIEW", '"your_catalog"."your_schema"."shop_last_order_view"')


class ShopLastOrderChecker:
    """
    Monitors shop activity by checking the last order update timestamp per shop.

    Prerequisites:
        - A Dremio view/table must exist at SHOP_ORDER_VIEW
        - Required columns: shop_code (str), shop_id (str), shop_name (str), last_update_order (timestamp)

    Example view SQL (adapt to your schema):
        SELECT
            shop_code,
            shop_id,
            shop_name,
            MAX(order_updated_at) AS last_update_order
        FROM your_catalog.your_schema.orders
        GROUP BY shop_code, shop_id, shop_name
    """

    def sync_data(self):
        """Query shop order data and alert on shops inactive beyond threshold."""
        try:
            with DremioConnection() as conn:
                sql = f"""
                SELECT
                    shop_code,
                    shop_id,
                    shop_name,
                    last_update_order
                FROM {SHOP_ORDER_VIEW}
                ORDER BY last_update_order ASC
                """
                df, _ = conn.query_to_dataframe(sql)

                total_rows = len(df)
                log.log_message(
                    level="INFO",
                    app="Shop Active Monitor",
                    message=f"total_shops={total_rows}"
                )

                if total_rows == 0:
                    alert.send_lark_message(
                        level="SUCCESSFULLY",
                        app="Shop Active Monitor",
                        module="🩺 Shop Orders Active Doctor",
                        message="No shops to monitor."
                    )
                    return

                # Standardize datetime
                df["last_update_order"] = pd.to_datetime(df["last_update_order"], errors="coerce")
                threshold_date = datetime.now() - timedelta(days=INACTIVE_DAYS_THRESHOLD)

                # Flag shops with no orders or orders older than threshold
                df_alert = df[
                    df["last_update_order"].isna() |
                    (df["last_update_order"] < threshold_date)
                ]
                alert_count = len(df_alert)

                if alert_count == 0:
                    alert.send_lark_message(
                        level="SUCCESSFULLY",
                        app="Shop Active Monitor",
                        module="🩺 Shop Orders Active Doctor",
                        message="🟢 All shops are active!"
                    )
                else:
                    preview = (
                        df_alert
                        .sort_values("last_update_order", na_position="first")
                        .head(20)
                        .to_dict(orient="records")
                    )
                    lines = "\n".join([
                        f"- {r['shop_code']} | {r['shop_name']} | last_order: {r['last_update_order']}"
                        for r in preview
                    ])

                    log.log_message(
                        level="WARNING",
                        app="Shop Active Monitor",
                        message=f"{alert_count} shops inactive > {INACTIVE_DAYS_THRESHOLD} days\n{lines}"
                    )
                    alert.send_lark_message(
                        level="WARNING",
                        app="Shop Active Monitor",
                        module="🩺 Shop Orders Active Doctor",
                        message=(
                            f"🚨 {alert_count} shop(s) have NOT received orders "
                            f"in the last {INACTIVE_DAYS_THRESHOLD} days:\n{lines}"
                        )
                    )

        except (QueryError, ConnectionError) as e:
            log.log_message(level="ERROR", app="Shop Active Monitor", message=f"error: {e}")
            alert.send_lark_message(
                level="ERROR",
                app="Shop Active Monitor",
                module="🩺 Shop Orders Active Doctor",
                message=f"⚠️ error: {e}"
            )
