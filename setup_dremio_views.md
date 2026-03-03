# 📐 Setting Up Dremio Monitor Views

This guide explains how to create the 3 Dremio views required by the monitor.  
These views act as the **data contract** between your Dremio environment and the monitor service.

---

## View 1 — `reflection_monitor`

Used by: `ReflectionChecker`

This view should return rows **only when reflections have problems** (FAILED, EXPIRED, or stuck).

```sql
-- Create in your Dremio Space, e.g. "Data Platform"."reflection_monitor"
-- Adapt column names to match your Dremio version

CREATE OR REPLACE VIEW "Data Platform"."reflection_monitor" AS
SELECT
    reflection_id,
    reflection_name,
    status,
    dataset_name,
    last_refreshed_at,
    -- Optional: add error_message if available in your Dremio sys tables
    '' AS error_message
FROM sys.reflections
WHERE status NOT IN ('ENABLED', 'CAN_ACCELERATE')
  AND is_enabled = true;
```

**Expected schema:**

| Column | Type | Required | Description |
|--------|------|----------|-------------|
| `reflection_id` | VARCHAR | ✅ | Unique reflection ID |
| `reflection_name` | VARCHAR | ✅ | Human-readable name |
| `status` | VARCHAR | ✅ | e.g. FAILED, EXPIRED, REFRESH_SUBMITTED |
| `dataset_name` | VARCHAR | ✅ | Underlying dataset path |
| `last_refreshed_at` | TIMESTAMP | ❌ | Last successful refresh |
| `error_message` | VARCHAR | ❌ | Error detail if available |

---

## View 2 — `table_freshness_monitor`

Used by: `DataFreshnessChecker`

A **registry table** that you manage. Add each table you want to monitor with its SLA tier.

```sql
-- Option A: Create as a static table (recommended for production)
CREATE TABLE "Data Platform"."table_freshness_monitor" (
    table_name      VARCHAR,     -- Fully qualified name: schema.table
    last_updated    TIMESTAMP,   -- Populated via a scheduled job or trigger
    type            VARCHAR(2),  -- P0 / P1 / P2 / P3
    owner           VARCHAR,     -- Team or person responsible
    description     VARCHAR      -- Optional note
);

-- Option B: Create as a view joining sys.tables with a config list
-- Useful if you want to auto-detect last_updated from metadata
CREATE OR REPLACE VIEW "Data Platform"."table_freshness_monitor" AS
SELECT
    table_schema || '.' || table_name AS table_name,
    last_modified_time AS last_updated,
    'P1' AS type,       -- Default SLA — adjust per table
    'data-team' AS owner
FROM information_schema.tables
WHERE table_schema NOT IN ('sys', 'INFORMATION_SCHEMA');
```

**SLA Tiers:**

| Type | Meaning | Alert Triggered When |
|------|---------|----------------------|
| P0 | Must update TODAY | `last_updated.date < today` |
| P1 | Within 24 hours | `last_updated < now - 24h` |
| P2 | Within 48 hours | `last_updated < now - 48h` |
| P3 | Within 72 hours | `last_updated < now - 72h` |

**Expected schema:**

| Column | Type | Required |
|--------|------|----------|
| `table_name` | VARCHAR | ✅ |
| `last_updated` | TIMESTAMP | ✅ (NULL = never updated → always alerts) |
| `type` | VARCHAR | ✅ (P0/P1/P2/P3) |
| `owner` | VARCHAR | ❌ |

---

## View 3 — `shop_last_order_view`

Used by: `ShopLastOrderChecker`

Adapt this to your specific order schema.

```sql
-- Example: last order update per active shop
CREATE OR REPLACE VIEW "your_catalog"."your_schema"."shop_last_order_view" AS
SELECT
    s.shop_code,
    s.shop_id,
    s.shop_name,
    MAX(o.updated_at) AS last_update_order
FROM your_schema.shops AS s
LEFT JOIN your_schema.orders AS o
    ON s.shop_id = o.shop_id
WHERE s.is_active = true
GROUP BY s.shop_code, s.shop_id, s.shop_name;
```

**Expected schema:**

| Column | Type | Required |
|--------|------|----------|
| `shop_code` | VARCHAR | ✅ |
| `shop_id` | VARCHAR | ✅ |
| `shop_name` | VARCHAR | ✅ |
| `last_update_order` | TIMESTAMP | ✅ (NULL = no orders ever) |

---

## Setting View Paths in `.env`

After creating the views, update your `.env`:

```env
REFLECTION_MONITOR_VIEW="Data Platform"."reflection_monitor"
FRESHNESS_MONITOR_VIEW="Data Platform"."table_freshness_monitor"
SHOP_ORDER_VIEW="your_catalog"."your_schema"."shop_last_order_view"
```
