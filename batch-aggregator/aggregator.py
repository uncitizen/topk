"""
Batch aggregator (batch layer of Lambda Architecture):
- Runs every 60 seconds
- Reads raw sales from PostgreSQL
- Computes accurate rollups at multiple granularities
- Reconciles with stream_rollups into merged_rollups
- Publishes top-K to Redis
- Logs trace events
"""

import json
import os
import time
from collections import defaultdict
from datetime import datetime, timedelta

import psycopg2
import psycopg2.extras
import redis
import urllib.request
from prometheus_client import Counter, Histogram, Gauge, start_http_server

from topk import top_k_by_revenue

PG_DSN = os.getenv("PG_DSN", "host=postgres dbname=topsale user=topsale password=topsale")
TOP_K_PRODUCTS = int(os.getenv("TOP_K_PRODUCTS", "10"))
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
BATCH_INTERVAL = int(os.getenv("BATCH_INTERVAL", "60"))

batch_duration = Histogram("batch_duration_seconds", "Batch job duration")
rows_processed = Counter("batch_rows_processed_total", "Rows processed by batch")
reconciliation_lag = Gauge("batch_reconciliation_lag_seconds", "Lag between batch and wall clock")

WINDOW_CONFIGS = [
    ("hour", "YYYY-MM-DD HH24:00:00", "1 hour"),
    ("day", "YYYY-MM-DD", "1 day"),
    ("week", "IYYY-IW", None),
    ("month", "YYYY-MM-01", "1 month"),
    ("year", "YYYY-01-01", "1 year"),
]

CATEGORIES = [
    "Electronics", "Clothing", "Food & Beverage", "Home & Garden",
    "Health & Beauty", "Sports & Outdoors", "Books & Media", "Office Supplies",
]


def wait_for_deps():
    print("Waiting for PostgreSQL...")
    while True:
        try:
            conn = psycopg2.connect(PG_DSN)
            conn.close()
            break
        except Exception:
            time.sleep(2)

    print("Waiting for Redis...")
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT)
    while True:
        try:
            r.ping()
            break
        except Exception:
            time.sleep(2)

    print("Dependencies ready.")


def compute_batch_rollups(conn):
    cur = conn.cursor()

    for wtype, trunc_fmt, _ in WINDOW_CONFIGS:
        if wtype == "week":
            sql = """
                INSERT INTO batch_rollups (window_type, window_start, category, total_revenue, total_quantity, transaction_count, updated_at)
                SELECT 'week',
                       date_trunc('week', event_time),
                       category,
                       SUM(total_amount),
                       SUM(quantity),
                       COUNT(*),
                       NOW()
                FROM sales
                GROUP BY date_trunc('week', event_time), category
                ON CONFLICT (window_type, window_start, category)
                DO UPDATE SET
                    total_revenue = EXCLUDED.total_revenue,
                    total_quantity = EXCLUDED.total_quantity,
                    transaction_count = EXCLUDED.transaction_count,
                    updated_at = NOW()
            """
        else:
            sql = f"""
                INSERT INTO batch_rollups (window_type, window_start, category, total_revenue, total_quantity, transaction_count, updated_at)
                SELECT '{wtype}',
                       TO_TIMESTAMP(TO_CHAR(event_time, '{trunc_fmt}'), '{trunc_fmt}'),
                       category,
                       SUM(total_amount),
                       SUM(quantity),
                       COUNT(*),
                       NOW()
                FROM sales
                GROUP BY TO_TIMESTAMP(TO_CHAR(event_time, '{trunc_fmt}'), '{trunc_fmt}'), category
                ON CONFLICT (window_type, window_start, category)
                DO UPDATE SET
                    total_revenue = EXCLUDED.total_revenue,
                    total_quantity = EXCLUDED.total_quantity,
                    transaction_count = EXCLUDED.transaction_count,
                    updated_at = NOW()
            """
        cur.execute(sql)

    conn.commit()
    cur.close()


def compute_product_rollups(conn):
    cur = conn.cursor()

    for wtype, trunc_fmt, _ in WINDOW_CONFIGS:
        if wtype == "week":
            sql = """
                INSERT INTO product_rollups (window_type, window_start, category, product_name, total_revenue, total_quantity, transaction_count, avg_unit_price, updated_at)
                SELECT 'week',
                       date_trunc('week', event_time),
                       category,
                       product_name,
                       SUM(total_amount),
                       SUM(quantity),
                       COUNT(*),
                       AVG(unit_price),
                       NOW()
                FROM sales
                GROUP BY date_trunc('week', event_time), category, product_name
                ON CONFLICT (window_type, window_start, category, product_name)
                DO UPDATE SET
                    total_revenue = EXCLUDED.total_revenue,
                    total_quantity = EXCLUDED.total_quantity,
                    transaction_count = EXCLUDED.transaction_count,
                    avg_unit_price = EXCLUDED.avg_unit_price,
                    updated_at = NOW()
            """
        else:
            sql = f"""
                INSERT INTO product_rollups (window_type, window_start, category, product_name, total_revenue, total_quantity, transaction_count, avg_unit_price, updated_at)
                SELECT '{wtype}',
                       TO_TIMESTAMP(TO_CHAR(event_time, '{trunc_fmt}'), '{trunc_fmt}'),
                       category,
                       product_name,
                       SUM(total_amount),
                       SUM(quantity),
                       COUNT(*),
                       AVG(unit_price),
                       NOW()
                FROM sales
                GROUP BY TO_TIMESTAMP(TO_CHAR(event_time, '{trunc_fmt}'), '{trunc_fmt}'), category, product_name
                ON CONFLICT (window_type, window_start, category, product_name)
                DO UPDATE SET
                    total_revenue = EXCLUDED.total_revenue,
                    total_quantity = EXCLUDED.total_quantity,
                    transaction_count = EXCLUDED.transaction_count,
                    avg_unit_price = EXCLUDED.avg_unit_price,
                    updated_at = NOW()
            """
        cur.execute(sql)

    conn.commit()
    cur.close()


def reconcile(conn):
    """Merge stream and batch rollups: use batch for completed windows, stream for current."""
    cur = conn.cursor()

    cur.execute("DELETE FROM merged_rollups")

    cur.execute("""
        INSERT INTO merged_rollups (window_type, window_start, category, total_revenue, total_quantity, transaction_count, source, updated_at)
        SELECT
            COALESCE(b.window_type, s.window_type),
            COALESCE(b.window_start, s.window_start),
            COALESCE(b.category, s.category),
            COALESCE(b.total_revenue, s.total_revenue),
            COALESCE(b.total_quantity, s.total_quantity),
            COALESCE(b.transaction_count, s.transaction_count),
            CASE WHEN b.window_type IS NOT NULL THEN 'batch' ELSE 'stream' END,
            NOW()
        FROM batch_rollups b
        FULL OUTER JOIN stream_rollups s
            ON b.window_type = s.window_type
            AND b.window_start = s.window_start
            AND b.category = s.category
        ON CONFLICT (window_type, window_start, category)
        DO UPDATE SET
            total_revenue = EXCLUDED.total_revenue,
            total_quantity = EXCLUDED.total_quantity,
            transaction_count = EXCLUDED.transaction_count,
            source = EXCLUDED.source,
            updated_at = NOW()
    """)

    conn.commit()
    cur.close()


def publish_to_redis(conn, r):
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    for period in ["week", "month", "quarter", "year"]:
        wtype = period
        if period == "quarter":
            wtype = "month"

        cur.execute("""
            SELECT category,
                   SUM(total_revenue) as total_revenue,
                   SUM(total_quantity) as total_quantity,
                   SUM(transaction_count) as transaction_count
            FROM merged_rollups
            WHERE window_type = %s
            GROUP BY category
        """, (wtype,))

        category_rows = [
            {
                "category": row["category"],
                "total_revenue": float(row["total_revenue"]),
                "total_quantity": int(row["total_quantity"]),
                "transaction_count": int(row["transaction_count"]),
            }
            for row in cur.fetchall()
        ]
        r.set(f"top-sales:{period}", json.dumps(top_k_by_revenue(category_rows, len(category_rows))), ex=120)

        cur.execute("""
            SELECT category,
                   product_name,
                   SUM(total_revenue) as total_revenue,
                   SUM(total_quantity) as total_quantity,
                   SUM(transaction_count) as transaction_count,
                   AVG(avg_unit_price) as avg_unit_price
            FROM product_rollups
            WHERE window_type = %s
            GROUP BY category, product_name
        """, (wtype,))

        by_category: dict[str, list] = defaultdict(list)
        for row in cur.fetchall():
            by_category[row["category"]].append({
                "product_name": row["product_name"],
                "category": row["category"],
                "total_revenue": float(row["total_revenue"]),
                "total_quantity": int(row["total_quantity"]),
                "transaction_count": int(row["transaction_count"]),
                "avg_unit_price": float(row["avg_unit_price"]),
            })

        for cat, products in by_category.items():
            top_products = top_k_by_revenue(products, TOP_K_PRODUCTS)
            r.set(f"top-products:{period}:{cat}", json.dumps(top_products), ex=120)

    cur.execute("SELECT COUNT(*) as cnt FROM sales")
    row_count = cur.fetchone()["cnt"]
    rows_processed.inc(row_count)

    cur.close()


def log_trace_stages(conn, r):
    """For recently ingested events (last 5 min), log batch/merge/cache stages to Redis."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("""
        SELECT DISTINCT trace_id FROM sales
        WHERE trace_id IS NOT NULL
          AND ingested_at >= NOW() - INTERVAL '5 minutes'
    """)
    recent_traces = cur.fetchall()
    cur.close()

    now = datetime.now().isoformat()
    traced = 0
    for row in recent_traces:
        tid = row["trace_id"]
        key = f"trace:{tid}"
        raw_list = r.lrange(key, 0, -1)
        if not raw_list:
            continue
        existing_stages = set()
        for raw in raw_list:
            val = raw if isinstance(raw, str) else raw.decode("utf-8")
            existing_stages.add(json.loads(val)["stage"])

        new_stages = []
        for stage, details in [
            ("batch_rolled", {"source": "batch_aggregator", "windows": "hour,day,week,month,year"}),
            ("merged", {"source": "reconciliation", "method": "FULL OUTER JOIN batch+stream"}),
            ("cached", {"source": "redis", "keys": "top-sales:*, top-products:* (min-heap top-K)"}),
        ]:
            if stage not in existing_stages:
                r.rpush(key, json.dumps({"stage": stage, "timestamp": now, "details": details}))
                new_stages.append(stage)

        if new_stages:
            r.expire(key, 3600)
            traced += 1

    if traced > 0:
        print(f"  Traced {traced} recent events through batch pipeline")


def run_batch_cycle():
    conn = psycopg2.connect(PG_DSN)
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

    start = time.time()
    try:
        compute_batch_rollups(conn)
        compute_product_rollups(conn)
        reconcile(conn)
        publish_to_redis(conn, r)
        log_trace_stages(conn, r)

        try:
            req = urllib.request.Request(
                "http://backend:8000/api/forecast/retrain",
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            urllib.request.urlopen(req, timeout=30)
            print("  Prophet models retrained")
        except Exception as e:
            print(f"  Retrain request failed: {e}")

        duration = time.time() - start
        batch_duration.observe(duration)
        reconciliation_lag.set(duration)

        print(f"Batch cycle complete in {duration:.2f}s")
    except Exception as e:
        print(f"Batch cycle error: {e}")
        conn.rollback()
    finally:
        conn.close()


def main():
    start_http_server(9091)
    print("Prometheus metrics server on :9091")

    wait_for_deps()

    print("Waiting 30s for initial data to arrive via Flink...")
    time.sleep(30)

    while True:
        run_batch_cycle()
        time.sleep(BATCH_INTERVAL)


if __name__ == "__main__":
    main()
