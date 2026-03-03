"""
Unit Tests — Dremio Monitor Checkers
Uses mocked DremioConnection so no real Dremio instance is needed.
Run: pytest tests/ -v
"""
import pandas as pd
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────
def make_mock_conn(df: pd.DataFrame):
    """Create a mock DremioConnection that returns the given DataFrame."""
    mock_conn = MagicMock()
    mock_conn.__enter__ = MagicMock(return_value=mock_conn)
    mock_conn.__exit__ = MagicMock(return_value=False)
    mock_conn.query_to_dataframe.return_value = (df, "SELECT * FROM mock")
    return mock_conn


# ═══════════════════════════════════════════════
# TEST: ReflectionChecker
# ═══════════════════════════════════════════════
class TestReflectionChecker:

    def _run(self, df):
        from src.app.reflection_checker import ReflectionChecker
        with patch("src.app.reflection_checker.DremioConnection") as MockConn, \
             patch("src.app.reflection_checker.alert") as mock_alert, \
             patch("src.app.reflection_checker.log"):
            MockConn.return_value = make_mock_conn(df)
            checker = ReflectionChecker()
            checker.sync_data()
            return mock_alert

    def test_no_errors_sends_success(self):
        """When no broken reflections → SUCCESSFULLY alert."""
        df = pd.DataFrame(columns=["reflection_id", "status", "dataset_name"])
        mock_alert = self._run(df)
        mock_alert.send_lark_message.assert_called_once()
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "SUCCESSFULLY"

    def test_with_errors_sends_error_alert(self):
        """When broken reflections exist → ERROR alert with count."""
        df = pd.DataFrame([
            {"reflection_id": "refl_001", "status": "FAILED", "dataset_name": "sales.orders"},
            {"reflection_id": "refl_002", "status": "EXPIRED", "dataset_name": "catalog.products"},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "ERROR"
        assert "2" in call_kwargs["message"]

    def test_missing_columns_handled_gracefully(self):
        """Checker should not crash if optional columns are absent."""
        df = pd.DataFrame([{"reflection_id": "refl_003"}])  # no status/dataset_name
        mock_alert = self._run(df)
        assert mock_alert.send_lark_message.called


# ═══════════════════════════════════════════════
# TEST: DataFreshnessChecker
# ═══════════════════════════════════════════════
class TestDataFreshnessChecker:

    def _run(self, df):
        from src.app.data_freshness_monitor import DataFreshnessChecker
        with patch("src.app.data_freshness_monitor.DremioConnection") as MockConn, \
             patch("src.app.data_freshness_monitor.alert") as mock_alert, \
             patch("src.app.data_freshness_monitor.log"):
            MockConn.return_value = make_mock_conn(df)
            checker = DataFreshnessChecker()
            checker.sync_data()
            return mock_alert

    def test_all_fresh_sends_success(self):
        """Tables updated recently → SUCCESSFULLY alert."""
        df = pd.DataFrame([
            {"table_name": "sales.orders", "last_updated": datetime.now().isoformat(), "type": "P0"},
            {"table_name": "catalog.products", "last_updated": datetime.now().isoformat(), "type": "P1"},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "SUCCESSFULLY"

    def test_p0_stale_yesterday_triggers_warning(self):
        """P0 table updated yesterday (not today) → WARNING."""
        yesterday = (datetime.now() - timedelta(days=1)).isoformat()
        df = pd.DataFrame([
            {"table_name": "finance.revenue", "last_updated": yesterday, "type": "P0"},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "WARNING"

    def test_null_last_updated_triggers_warning(self):
        """Table with NULL last_updated → WARNING regardless of type."""
        df = pd.DataFrame([
            {"table_name": "hr.headcount", "last_updated": None, "type": "P3"},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "WARNING"

    def test_empty_table_sends_success(self):
        """No tables registered → SUCCESSFULLY (nothing to alert)."""
        df = pd.DataFrame(columns=["table_name", "last_updated", "type"])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "SUCCESSFULLY"

    def test_p1_breached_48h_ago_triggers_warning(self):
        """P1 table not updated for 48h → WARNING (SLA is 24h)."""
        old_ts = (datetime.now() - timedelta(hours=48)).isoformat()
        df = pd.DataFrame([
            {"table_name": "marketing.rfm", "last_updated": old_ts, "type": "P1"},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "WARNING"


# ═══════════════════════════════════════════════
# TEST: ShopLastOrderChecker
# ═══════════════════════════════════════════════
class TestShopLastOrderChecker:

    def _run(self, df):
        from src.app.shop_last_order_checker import ShopLastOrderChecker
        with patch("src.app.shop_last_order_checker.DremioConnection") as MockConn, \
             patch("src.app.shop_last_order_checker.alert") as mock_alert, \
             patch("src.app.shop_last_order_checker.log"):
            MockConn.return_value = make_mock_conn(df)
            checker = ShopLastOrderChecker()
            checker.sync_data()
            return mock_alert

    def test_all_active_sends_success(self):
        """All shops have recent orders → SUCCESSFULLY."""
        recent = datetime.now().isoformat()
        df = pd.DataFrame([
            {"shop_code": "SHOP_001", "shop_id": "s001", "shop_name": "Store A", "last_update_order": recent},
            {"shop_code": "SHOP_002", "shop_id": "s002", "shop_name": "Store B", "last_update_order": recent},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "SUCCESSFULLY"

    def test_inactive_shop_triggers_warning(self):
        """Shop inactive for 45 days → WARNING."""
        old_ts = (datetime.now() - timedelta(days=45)).isoformat()
        df = pd.DataFrame([
            {"shop_code": "SHOP_EU_003", "shop_id": "s003", "shop_name": "Old Store EU", "last_update_order": old_ts},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "WARNING"
        assert "1" in call_kwargs["message"]

    def test_null_last_order_triggers_warning(self):
        """Shop with NULL last_update_order → WARNING."""
        df = pd.DataFrame([
            {"shop_code": "SHOP_AS_006", "shop_id": "s006", "shop_name": "New Store", "last_update_order": None},
        ])
        mock_alert = self._run(df)
        call_kwargs = mock_alert.send_lark_message.call_args[1]
        assert call_kwargs["level"] == "WARNING"

    def test_empty_result_sends_success(self):
        """No shops returned → SUCCESSFULLY with info message."""
        df = pd.DataFrame(columns=["shop_code", "shop_id", "shop_name", "last_update_order"])
        mock_alert = self._run(df)
        assert mock_alert.send_lark_message.called


# ═══════════════════════════════════════════════
# TEST: LogSystems
# ═══════════════════════════════════════════════
class TestLogSystems:

    def test_log_message_prints(self, capsys):
        from src.log_alert.sync_log import LogSystems
        log = LogSystems()
        log.log_message(level="INFO", app="TestApp", message="Hello World")
        captured = capsys.readouterr()
        assert "INFO" in captured.out
        assert "TestApp" in captured.out
        assert "Hello World" in captured.out

    def test_unknown_level_still_prints(self, capsys):
        from src.log_alert.sync_log import LogSystems
        log = LogSystems()
        log.log_message(level="TRACE", app="TestApp", message="Trace msg")
        captured = capsys.readouterr()
        assert "TRACE" in captured.out
