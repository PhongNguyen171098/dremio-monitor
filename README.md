# 🩺 Dremio Monitor

> A **production-ready monitoring service** for Dremio Data Lakehouse environments.
> Automatically detects data issues and sends real-time alerts to Lark (Feishu).

---

## ✨ Features

| Module | Description |
|---|---|
| 🧠 **Reflection Doctor** | Detects broken or stale Dremio Reflections (accelerations) |
| 🛒 **Shop Activity Monitor** | Alerts when shops have not received orders beyond a configurable threshold |
| 🕐 **Data Freshness Monitor** | Enforces P0/P1/P2/P3 SLA rules on table update timestamps |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   main.py  (Scheduler)                   │
│        schedule.every(N).minutes → run each checker      │
└────────────┬────────────────────────────────────────────┘
             │
   ┌─────────┼──────────────────┐
   ▼         ▼                  ▼
ReflectionChecker  ShopLastOrderChecker  DataFreshnessChecker
   │               │                    │
   └───────────────┴────────────────────┘
                   │
        DremioConnection (Arrow Flight / REST Auth)
                   │
            Dremio Monitor Views
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
   LogSystems            AlertSystems
  (console log)        (Lark Webhook)
```

---

## 📋 Prerequisites

- Python 3.11+
- Docker (optional, for containerized deployment)
- Dremio instance (REST + Arrow Flight endpoints accessible)
- Lark bot webhook URL

### Dremio Monitor Views Required

Each checker queries a pre-built Dremio view. See [`docs/setup_dremio_views.md`](docs/setup_dremio_views.md) for full SQL setup guide.

| View | Used by | Returns |
|------|---------|---------|
| `reflection_monitor` | `ReflectionChecker` | Rows only when reflections have errors |
| `table_freshness_monitor` | `DataFreshnessChecker` | All monitored tables with SLA tier |
| `shop_last_order_view` | `ShopLastOrderChecker` | Last order timestamp per shop |

---

## 🚀 Setup

### 1. Clone & Install

```bash
git clone https://github.com/PhongNguyen171098/dremio-monitor.git
cd dremio-monitor

python -m venv venv
source venv/bin/activate       # Linux/Mac
# venv\Scripts\activate.ps1   # Windows

pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp env.example .env
# Edit .env with your actual values
```

Key variables:

| Variable | Description | Example |
|---|---|---|
| `DREMIO_HTTP_ENDPOINT` | Dremio REST API URL | `http://dremio-host:9047` |
| `DREMIO_GRPC_ENDPOINT` | Arrow Flight endpoint | `grpc://dremio-host:32010` |
| `DREMIO_USERNAME` | Service account username | `monitor_user` |
| `DREMIO_PASSWORD` | Service account password | `***` |
| `LARK_WEBHOOK_URL` | Lark bot webhook | `https://open.larksuite.com/...` |
| `SCHEDULE_REFLECTION_CHECKER` | Schedule string | `schedule.every(30).minutes` |
| `SHOP_INACTIVE_DAYS_THRESHOLD` | Days before shop flagged | `30` |
| `REFLECTION_MONITOR_VIEW` | Dremio view path | `"Data Platform"."reflection_monitor"` |
| `FRESHNESS_MONITOR_VIEW` | Dremio view path | `"Data Platform"."table_freshness_monitor"` |
| `SHOP_ORDER_VIEW` | Dremio view path | `"catalog"."schema"."shop_view"` |

### 3. Run

```bash
python main.py
```

---

## 🐳 Docker Deployment

```bash
docker build -t dremio-monitor .
docker run -d --env-file .env --name dremio-monitor dremio-monitor
```

---

## 📁 Project Structure

```
dremio-monitor/
│
├── src/
│   ├── app/
│   │   ├── reflection_checker.py       ← Dremio Reflection health check
│   │   ├── shop_last_order_checker.py  ← Shop order activity monitor
│   │   └── data_freshness_monitor.py   ← Table SLA freshness monitor
│   │
│   ├── log_alert/
│   │   ├── sync_alert.py               ← Lark alert sender
│   │   └── sync_log.py                 ← Console logger
│   │
│   └── data/
│       ├── connection.py               ← Dremio connection (retry + context manager)
│       └── settings.py                 ← Pydantic settings from .env
│
├── tests/
│   ├── conftest.py                     ← pytest path setup
│   └── test_checkers.py                ← 13 unit tests (no Dremio needed)
│
├── docs/
│   └── setup_dremio_views.md           ← SQL guide to create monitor views
│
├── sample_data/
│   ├── reflection_monitor_sample.csv
│   ├── table_freshness_monitor_sample.csv
│   └── shop_last_order_sample.csv
│
├── env.example                         ← Template — copy to .env
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## 🧪 Running Tests

No real Dremio connection needed — all tests use mocked connections.

```bash
pip install pytest
pytest tests/ -v
```

---

## 🔔 Alert Examples

### ✅ All Clear
```
✅ SUCCESSFULLY: Dremio Monitor
MODULE: 🩺 Reflection Doctor
MESSAGE: 🧠 All reflections are healthy!
```

### 🚨 Error Alert
```
❌ ERROR: Dremio Monitor
MODULE: 🩺 Reflection Doctor
MESSAGE: 🚨 3 reflection(s) have issues:
- reflection_id=abc123 | status=FAILED | dataset=orders_daily
- reflection_id=def456 | status=EXPIRED | dataset=product_catalog
```

### ⚠️ Warning Alert
```
⚠️ WARNING: Data Freshness Monitor
MODULE: 🩺 Table Freshness Doctor
MESSAGE: 🚨 2 table(s) have not been updated within SLA:
- [P0] sales.fact_orders | last_updated: 2025-01-15 18:00:00
- [P1] dim.customers     | last_updated: 2025-01-14 10:30:00
```

---

## 📊 Data Freshness SLA Tiers

| Priority | Rule | Alert When |
|----------|------|-----------|
| **P0** | Must update **today** | `last_updated.date < today` |
| **P1** | Within **24 hours** | `last_updated < now - 24h` |
| **P2** | Within **48 hours** | `last_updated < now - 48h` |
| **P3** | Within **72 hours** | `last_updated < now - 72h` |
| **NULL** | Never updated | Always alerts |

---

## 🔧 Extending the Monitor

To add a new checker:

1. Create `src/app/your_checker.py` with a class implementing `sync_data()`
2. Register in `main.py`:

```python
your_checker = YourChecker()
schedule_jobs.append(("SCHEDULE_YOUR_CHECKER", your_checker.sync_data))
```

3. Add `SCHEDULE_YOUR_CHECKER=schedule.every(1).hours` to `env.example` and `.env`

---

## 🛡️ Security Notes

- **Never commit `.env`** — blocked by `.gitignore`
- Use a **read-only service account** in Dremio for monitoring
- Rotate credentials regularly

---

## 📦 Tech Stack

| Tool | Purpose |
|---|---|
| `dremio-simple-query` | Arrow Flight query execution |
| `pandas` | DataFrame processing |
| `schedule` | Lightweight cron-style scheduler |
| `pydantic-settings` | Type-safe config from `.env` |
| `requests` | REST auth + Lark webhook |
| `python-dotenv` | `.env` file loading |

---

**Author:** Phong Nguyen | Data Governance & Platform Engineer
📧 phongnguyen.n321@gmail.com | [LinkedIn](https://www.linkedin.com/in/phong-nguyễn-988b54215/) | [GitHub](https://github.com/PhongNguyen171098)
