import json
import os
import uuid
from datetime import datetime
from typing import Optional

import pandas as pd
from confluent_kafka import Producer as KafkaProducer
from fastapi import FastAPI, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, make_asgi_app
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text
from sqlalchemy.orm import Session

from .cache import cache_get, cache_set, get_redis
from .database import get_db
from .forecast import (
    forecast_all_categories,
    forecast_products_for_category,
    forecast_product,
    clear_cache,
    retrain_all,
)
from .models import (
    CategorySales, TrendPoint, ForecastPoint, CategoryForecast, ProductForecast,
    SummaryStats, ProductSales, IngestRequest, IngestResponse,
    TraceResponse, TraceStep,
)
from .topk import top_k_by_revenue

app = FastAPI(title="QuickBooks Commerce - Top Sales by Category")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

Instrumentator(
    excluded_handlers=["/metrics"],
).instrument(app).expose(app)

cache_hits = Counter("api_cache_hits_total", "Cache hits", ["endpoint"])
cache_misses = Counter("api_cache_misses_total", "Cache misses", ["endpoint"])

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:29092")
_kafka_producer = None


def _get_kafka_producer():
    global _kafka_producer
    if _kafka_producer is None:
        _kafka_producer = KafkaProducer({
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "client.id": "api-ingest",
        })
    return _kafka_producer


CATEGORIES = [
    "Electronics", "Clothing", "Food & Beverage", "Home & Garden",
    "Health & Beauty", "Sports & Outdoors", "Books & Media", "Office Supplies",
]

PERIOD_MAP = {"week": "week", "month": "month", "quarter": "month", "year": "year"}
TOP_K_PRODUCTS = 10


def _rows_to_product_sales(rows: list[dict]) -> list[ProductSales]:
    return [
        ProductSales(
            product_name=r["product_name"],
            category=r["category"],
            total_revenue=round(float(r["total_revenue"]), 2),
            total_quantity=int(r["total_quantity"]),
            transaction_count=int(r["transaction_count"]),
            avg_unit_price=round(float(r["avg_unit_price"]), 2),
        )
        for r in rows
    ]


def _build_forecast_points(rev_hist, rev_fc, qty_hist, qty_fc, period: str):
    if rev_hist.empty:
        return [], []

    freq = "MS" if period in ("month", "quarter") else ("YS" if period == "year" else "W")
    fmt = "%Y-%m" if period in ("month", "quarter") else "%Y" if period == "year" else "%Y-%m-%d"

    hist_rev = rev_hist.set_index("ds").resample(freq)["y"].sum()
    hist_qty = qty_hist.set_index("ds").resample(freq)["y"].sum()
    hist_combined = pd.concat([hist_rev, hist_qty], axis=1, keys=["revenue", "quantity"]).fillna(0)

    historical = [
        TrendPoint(
            period=idx.strftime(fmt),
            revenue=round(float(row["revenue"]), 2),
            quantity=int(row["quantity"]),
        )
        for idx, row in hist_combined.iterrows()
    ]

    if rev_fc.empty:
        return historical, []

    fc_rev = rev_fc.set_index("ds").resample(freq).agg(
        {"yhat": "sum", "yhat_lower": "sum", "yhat_upper": "sum"}
    )
    fc_qty = qty_fc.set_index("ds").resample(freq).agg(
        {"yhat": "sum", "yhat_lower": "sum", "yhat_upper": "sum"}
    )
    fc_combined = pd.concat([fc_rev, fc_qty], axis=1, keys=["revenue", "quantity"]).fillna(0)

    forecast = [
        ForecastPoint(
            period=idx.strftime(fmt),
            predicted_revenue=round(max(row[("revenue", "yhat")], 0), 2),
            lower_bound=round(max(row[("revenue", "yhat_lower")], 0), 2),
            upper_bound=round(max(row[("revenue", "yhat_upper")], 0), 2),
            predicted_quantity=int(max(row[("quantity", "yhat")], 0)),
            quantity_lower_bound=int(max(row[("quantity", "yhat_lower")], 0)),
            quantity_upper_bound=int(max(row[("quantity", "yhat_upper")], 0)),
        )
        for idx, row in fc_combined.iterrows()
    ]
    return historical, forecast


@app.get("/api/categories", response_model=list[str])
def list_categories():
    return CATEGORIES


@app.get("/api/top-sales", response_model=list[CategorySales])
def get_top_sales(
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
    db: Session = Depends(get_db),
):
    cache_key = f"top-sales:{period}"
    cached = cache_get(cache_key)
    if cached:
        cache_hits.labels(endpoint="top-sales").inc()
        return [CategorySales(**row) for row in cached]

    cache_misses.labels(endpoint="top-sales").inc()
    wtype = PERIOD_MAP[period]

    result = db.execute(text("""
        SELECT category,
               SUM(total_revenue) as total_revenue,
               SUM(total_quantity) as total_quantity,
               SUM(transaction_count) as transaction_count
        FROM merged_rollups
        WHERE window_type = :wtype
        GROUP BY category
        ORDER BY SUM(total_revenue) DESC
    """), {"wtype": wtype})

    rows = [
        CategorySales(
            category=r.category,
            total_revenue=round(float(r.total_revenue), 2),
            total_quantity=int(r.total_quantity),
            transaction_count=int(r.transaction_count),
        )
        for r in result
    ]

    cache_set(cache_key, [r.model_dump() for r in rows])
    return rows


@app.get("/api/top-products", response_model=list[ProductSales])
def get_top_products(
    category: str = Query(...),
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    cache_key = f"top-products:{period}:{category}"
    cached = cache_get(cache_key)
    if cached:
        cache_hits.labels(endpoint="top-products").inc()
        rows = cached[:limit]
        return _rows_to_product_sales(rows)

    cache_misses.labels(endpoint="top-products").inc()
    wtype = PERIOD_MAP[period]

    result = db.execute(text("""
        SELECT product_name, category,
               SUM(total_revenue) as total_revenue,
               SUM(total_quantity) as total_quantity,
               SUM(transaction_count) as transaction_count,
               AVG(avg_unit_price) as avg_unit_price
        FROM product_rollups
        WHERE window_type = :wtype AND category = :cat
        GROUP BY product_name, category
    """), {"wtype": wtype, "cat": category})

    rows = [
        {
            "product_name": r.product_name,
            "category": r.category,
            "total_revenue": float(r.total_revenue),
            "total_quantity": int(r.total_quantity),
            "transaction_count": int(r.transaction_count),
            "avg_unit_price": float(r.avg_unit_price),
        }
        for r in result
    ]
    top_rows = top_k_by_revenue(rows, min(limit, TOP_K_PRODUCTS))
    cache_set(cache_key, top_rows)
    return _rows_to_product_sales(top_rows)


@app.get("/api/trends", response_model=list[TrendPoint])
def get_trends(
    category: str = Query(...),
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
    db: Session = Depends(get_db),
):
    wtype = PERIOD_MAP[period]

    result = db.execute(text("""
        SELECT window_start, total_revenue, total_quantity
        FROM merged_rollups
        WHERE window_type = :wtype AND category = :cat
        ORDER BY window_start
    """), {"wtype": wtype, "cat": category})

    fmt = "%Y-%m" if period in ("month", "quarter") else "%Y-%m-%d" if period == "week" else "%Y"
    return [
        TrendPoint(
            period=r.window_start.strftime(fmt),
            revenue=round(float(r.total_revenue), 2),
            quantity=int(r.total_quantity),
        )
        for r in result
    ]


_forecast_response_cache: dict[str, list[CategoryForecast]] = {}
_product_forecast_cache: dict[str, list[ProductForecast]] = {}


def _build_category_forecast_response(period: str) -> list[CategoryForecast]:
    period_days = {"week": 30, "month": 90, "quarter": 180, "year": 365}
    days = period_days.get(period, 90)

    results = forecast_all_categories(CATEGORIES, periods_ahead=days)
    output = []

    for cat, (rev_hist, rev_fc, qty_hist, qty_fc) in results.items():
        historical, forecast = _build_forecast_points(rev_hist, rev_fc, qty_hist, qty_fc, period)
        output.append(CategoryForecast(category=cat, forecast=forecast, historical=historical))

    return output


def _build_product_forecast_response(category: str, period: str) -> list[ProductForecast]:
    period_days = {"week": 30, "month": 90, "quarter": 180, "year": 365}
    days = period_days.get(period, 90)

    results = forecast_products_for_category(category, periods_ahead=days)
    output = []
    for product_name, (rev_hist, rev_fc, qty_hist, qty_fc) in results.items():
        historical, forecast = _build_forecast_points(rev_hist, rev_fc, qty_hist, qty_fc, period)
        output.append(ProductForecast(
            product_name=product_name,
            category=category,
            forecast=forecast,
            historical=historical,
        ))
    return output


def _build_single_product_forecast(category: str, product_name: str, period: str) -> ProductForecast:
    period_days = {"week": 30, "month": 90, "quarter": 180, "year": 365}
    days = period_days.get(period, 90)
    rev_hist, rev_fc, qty_hist, qty_fc = forecast_product(category, product_name, periods_ahead=days)
    historical, forecast = _build_forecast_points(rev_hist, rev_fc, qty_hist, qty_fc, period)
    return ProductForecast(
        product_name=product_name,
        category=category,
        forecast=forecast,
        historical=historical,
    )


def _cache_product_forecasts_to_redis(category: str, period: str, forecasts: list[ProductForecast]):
    cache_set(
        f"product-forecast:{period}:{category}",
        [f.model_dump() for f in forecasts],
        ttl=300,
    )


@app.get("/api/forecast", response_model=list[CategoryForecast])
def get_forecast(
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
):
    if period in _forecast_response_cache:
        return _forecast_response_cache[period]

    result = _build_category_forecast_response(period)
    _forecast_response_cache[period] = result
    return result


@app.get("/api/forecast/products", response_model=list[ProductForecast])
def get_product_forecasts(
    category: str = Query(...),
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
):
    cache_key = f"product-forecast:{period}:{category}"
    cached = cache_get(cache_key)
    if cached:
        cache_hits.labels(endpoint="forecast-products").inc()
        return [ProductForecast(**row) for row in cached]

    mem_key = f"{period}:{category}"
    if mem_key in _product_forecast_cache:
        return _product_forecast_cache[mem_key]

    cache_misses.labels(endpoint="forecast-products").inc()
    result = _build_product_forecast_response(category, period)
    _product_forecast_cache[mem_key] = result
    _cache_product_forecasts_to_redis(category, period, result)
    return result


@app.get("/api/forecast/product", response_model=ProductForecast)
def get_product_forecast(
    category: str = Query(...),
    product_name: str = Query(...),
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
):
    cache_key = f"product-forecast:{period}:{category}:{product_name}"
    cached = cache_get(cache_key)
    if cached:
        cache_hits.labels(endpoint="forecast-product").inc()
        return ProductForecast(**cached)

    cache_misses.labels(endpoint="forecast-product").inc()
    result = _build_single_product_forecast(category, product_name, period)
    cache_set(cache_key, result.model_dump(), ttl=300)
    return result


@app.get("/api/summary", response_model=SummaryStats)
def get_summary(
    period: str = Query("month", pattern="^(week|month|quarter|year)$"),
    db: Session = Depends(get_db),
):
    wtype = PERIOD_MAP[period]

    result = db.execute(text("""
        SELECT SUM(total_revenue) as total_revenue,
               SUM(total_quantity) as total_quantity,
               SUM(transaction_count) as total_transactions
        FROM merged_rollups
        WHERE window_type = :wtype
    """), {"wtype": wtype}).first()

    top = db.execute(text("""
        SELECT category,
               SUM(total_revenue) as rev,
               SUM(total_quantity) as qty
        FROM merged_rollups
        WHERE window_type = :wtype
        GROUP BY category
        ORDER BY SUM(total_revenue) DESC
        LIMIT 1
    """), {"wtype": wtype}).first()

    total_revenue = float(result.total_revenue) if result and result.total_revenue else 0
    total_quantity = int(result.total_quantity) if result and result.total_quantity else 0
    total_transactions = int(result.total_transactions) if result and result.total_transactions else 0

    period_labels = {"week": "This Week", "month": "This Month", "quarter": "This Quarter", "year": "This Year"}

    return SummaryStats(
        total_revenue=round(total_revenue, 2),
        total_quantity=total_quantity,
        total_transactions=total_transactions,
        top_category=top.category if top else "N/A",
        top_category_revenue=round(float(top.rev), 2) if top else 0,
        top_category_quantity=int(top.qty) if top and top.qty else 0,
        period_label=period_labels.get(period, period),
        growth_pct=None,
    )


@app.post("/api/forecast/retrain")
def retrain_forecast():
    clear_cache()
    retrain_all(CATEGORIES)
    new_cache: dict[str, list[CategoryForecast]] = {}
    new_product_cache: dict[str, list[ProductForecast]] = {}
    for p in ("week", "month", "quarter", "year"):
        new_cache[p] = _build_category_forecast_response(p)
        for cat in CATEGORIES:
            pf = _build_product_forecast_response(cat, p)
            new_product_cache[f"{p}:{cat}"] = pf
            _cache_product_forecasts_to_redis(cat, p, pf)
    _forecast_response_cache.clear()
    _forecast_response_cache.update(new_cache)
    _product_forecast_cache.clear()
    _product_forecast_cache.update(new_product_cache)
    return {"status": "retrained", "categories": len(CATEGORIES), "products_per_category": 5}


@app.post("/api/ingest", response_model=IngestResponse)
def ingest_event(req: IngestRequest):
    trace_id = str(uuid.uuid4())
    event = {
        "trace_id": trace_id,
        "event_time": datetime.now().isoformat(),
        "category": req.category,
        "product_name": req.product_name,
        "quantity": req.quantity,
        "unit_price": req.unit_price,
        "total_amount": round(req.quantity * req.unit_price, 2),
    }

    producer = _get_kafka_producer()
    producer.produce(
        "sales-events",
        key=req.category,
        value=json.dumps(event),
    )
    producer.flush()

    r = get_redis()
    r.rpush(f"trace:{trace_id}", json.dumps({
        "stage": "produced",
        "timestamp": datetime.now().isoformat(),
        "details": {"topic": "sales-events", "category": req.category},
    }))
    r.expire(f"trace:{trace_id}", 3600)

    return IngestResponse(trace_id=trace_id, status="published")


@app.get("/api/trace/{trace_id}", response_model=TraceResponse)
def get_trace(trace_id: str, db: Session = Depends(get_db)):
    steps = []

    r = get_redis()
    redis_steps = r.lrange(f"trace:{trace_id}", 0, -1)
    for raw in redis_steps:
        step = json.loads(raw)
        steps.append(TraceStep(**step))

    result = db.execute(
        text("SELECT * FROM sales WHERE trace_id = :tid LIMIT 1"),
        {"tid": trace_id},
    ).first()
    if result:
        steps.append(TraceStep(
            stage="raw_stored",
            timestamp=result.ingested_at.isoformat() if result.ingested_at else datetime.now().isoformat(),
            details={"table": "sales", "category": result.category, "amount": float(result.total_amount)},
        ))

    result2 = db.execute(
        text("SELECT COUNT(*) as cnt FROM event_trace WHERE trace_id = :tid"),
        {"tid": trace_id},
    ).first()
    if result2 and result2.cnt > 0:
        trace_rows = db.execute(
            text("SELECT stage, ts, details FROM event_trace WHERE trace_id = :tid ORDER BY ts"),
            {"tid": trace_id},
        ).fetchall()
        for tr in trace_rows:
            steps.append(TraceStep(
                stage=tr.stage,
                timestamp=tr.ts.isoformat(),
                details=tr.details,
            ))

    steps.sort(key=lambda s: s.timestamp)
    current_stage = steps[-1].stage if steps else "unknown"

    total_latency = None
    if len(steps) >= 2:
        try:
            first = datetime.fromisoformat(steps[0].timestamp)
            last = datetime.fromisoformat(steps[-1].timestamp)
            total_latency = (last - first).total_seconds() * 1000
        except Exception:
            pass

    return TraceResponse(
        trace_id=trace_id,
        steps=steps,
        current_stage=current_stage,
        total_latency_ms=total_latency,
    )
