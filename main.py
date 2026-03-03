"""
Dremio Monitor — Main Entry Point
Initializes all checkers and manages the schedule loop.
"""
import os
import time
import schedule
from dotenv import load_dotenv

from src.app.reflection_checker import ReflectionChecker
from src.app.shop_last_order_checker import ShopLastOrderChecker
from src.app.data_freshness_monitor import DataFreshnessChecker

# Load environment variables
load_dotenv()

print("🩺 Starting Dremio Monitor...")


def parse_schedule(schedule_str: str, func):
    """
    Parse a schedule string from .env and register the job.

    Args:
        schedule_str: e.g. 'schedule.every(30).minutes' or 'schedule.every().hour'
        func: The function to call on each trigger
    """
    try:
        eval(
            f"{schedule_str}.do(func)",
            {"schedule": schedule, "every": schedule.every},
            {"func": func}
        )
        print(f"  ✅ Scheduled: {func.__qualname__} → {schedule_str}")
    except Exception as e:
        print(f"  ❌ Cannot parse schedule '{schedule_str}': {e}")


def str2bool(val: str) -> bool:
    return val.strip().lower() in ("1", "true", "yes", "on")


def run_scheduler():
    """Initialize checkers, run startup jobs if configured, then enter schedule loop."""

    reflection_checker = ReflectionChecker()
    shop_checker = ShopLastOrderChecker()
    freshness_checker = DataFreshnessChecker()

    # --- Run on startup (optional) ---
    if str2bool(os.getenv("RUN_REFLECTION_CHECKER_ON_STARTUP", "false")):
        print("  🚀 Running ReflectionChecker on startup...")
        reflection_checker.sync_data()

    if str2bool(os.getenv("RUN_SHOP_LAST_ORDER_CHECKER_ON_STARTUP", "false")):
        print("  🚀 Running ShopLastOrderChecker on startup...")
        shop_checker.sync_data()

    if str2bool(os.getenv("RUN_DATA_FRESHNESS_CHECKER_ON_STARTUP", "false")):
        print("  🚀 Running DataFreshnessChecker on startup...")
        freshness_checker.sync_data()

    # --- Register scheduled jobs ---
    schedule_jobs = [
        ("SCHEDULE_REFLECTION_CHECKER",    reflection_checker.sync_data),
        ("SCHEDULE_SHOP_LAST_ORDER_CHECKER", shop_checker.sync_data),
        ("SCHEDULE_DATA_FRESHNESS_CHECKER",  freshness_checker.sync_data),
    ]

    print("\n📅 Registering scheduled jobs:")
    for env_key, func in schedule_jobs:
        schedule_str = os.getenv(env_key)
        if schedule_str:
            parse_schedule(schedule_str, func)
        else:
            print(f"  ⏭️  Skipped: {env_key} not set in .env")

    # --- Keep running ---
    print("\n✅ Dremio Monitor is running. Press Ctrl+C to stop.\n")
    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    run_scheduler()
