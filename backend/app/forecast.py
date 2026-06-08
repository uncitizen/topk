"""
Per-category and per-product time series forecasting using Facebook Prophet.
Reads daily aggregates from PostgreSQL batch_rollups / product_rollups.
"""

import logging

import pandas as pd
from prophet import Prophet
from sqlalchemy import text

from .database import SessionLocal

logging.getLogger("prophet").setLevel(logging.WARNING)
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)

METRIC_COLUMNS = {
    "revenue": "total_revenue",
    "quantity": "total_quantity",
}

TOP_K_PRODUCTS_FORECAST = 5


def _get_daily_series(category: str, metric: str = "revenue") -> pd.DataFrame:
    column = METRIC_COLUMNS[metric]
    db = SessionLocal()
    result = db.execute(
        text(f"""
            SELECT window_start AS ds, {column} AS y
            FROM batch_rollups
            WHERE window_type = 'day' AND category = :cat
            ORDER BY window_start
        """),
        {"cat": category},
    )
    rows = result.fetchall()
    db.close()

    if not rows:
        return pd.DataFrame(columns=["ds", "y"])

    df = pd.DataFrame(rows, columns=["ds", "y"])
    df["ds"] = pd.to_datetime(df["ds"])
    df["y"] = df["y"].astype(float)
    return df


def _get_product_daily_series(category: str, product_name: str, metric: str = "revenue") -> pd.DataFrame:
    column = METRIC_COLUMNS[metric]
    db = SessionLocal()
    result = db.execute(
        text(f"""
            SELECT window_start AS ds, {column} AS y
            FROM product_rollups
            WHERE window_type = 'day' AND category = :cat AND product_name = :prod
            ORDER BY window_start
        """),
        {"cat": category, "prod": product_name},
    )
    rows = result.fetchall()
    db.close()

    if not rows:
        return pd.DataFrame(columns=["ds", "y"])

    df = pd.DataFrame(rows, columns=["ds", "y"])
    df["ds"] = pd.to_datetime(df["ds"])
    df["y"] = df["y"].astype(float)
    return df


def get_top_product_names(category: str, limit: int = TOP_K_PRODUCTS_FORECAST) -> list[str]:
    db = SessionLocal()
    result = db.execute(
        text("""
            SELECT product_name
            FROM product_rollups
            WHERE window_type = 'day' AND category = :cat
            GROUP BY product_name
            ORDER BY SUM(total_revenue) DESC
            LIMIT :lim
        """),
        {"cat": category, "lim": limit},
    )
    names = [row[0] for row in result.fetchall()]
    db.close()
    return names


_model_cache: dict[str, Prophet] = {}
_prediction_cache: dict[str, tuple] = {}


def _model_key(category: str, metric: str, product_name: str | None = None) -> str:
    if product_name:
        return f"{category}:{product_name}:{metric}"
    return f"{category}:{metric}"


def _forecast_key(category: str, periods_ahead: int, product_name: str | None = None) -> str:
    if product_name:
        return f"{category}:{product_name}:{periods_ahead}"
    return f"{category}:{periods_ahead}"


def _get_or_train_model(category: str, metric: str, product_name: str | None = None) -> Prophet | None:
    cache_key = _model_key(category, metric, product_name)
    if cache_key in _model_cache:
        return _model_cache[cache_key]

    if product_name:
        df = _get_product_daily_series(category, product_name, metric)
    else:
        df = _get_daily_series(category, metric)

    if len(df) < 14:
        return None

    model = Prophet(
        yearly_seasonality=True,
        weekly_seasonality=True,
        daily_seasonality=False,
        changepoint_prior_scale=0.05,
    )
    model.fit(df)
    _model_cache[cache_key] = model
    return model


def _forecast_metric(
    category: str,
    metric: str,
    periods_ahead: int,
    product_name: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if product_name:
        historical = _get_product_daily_series(category, product_name, metric)
    else:
        historical = _get_daily_series(category, metric)

    model = _get_or_train_model(category, metric, product_name)
    if model is None or historical.empty:
        return historical, pd.DataFrame()

    future = model.make_future_dataframe(periods=periods_ahead)
    prediction = model.predict(future)

    last_historical_date = historical["ds"].max()
    forecast_only = prediction[prediction["ds"] > last_historical_date][
        ["ds", "yhat", "yhat_lower", "yhat_upper"]
    ].copy()

    return historical, forecast_only


def forecast_category(category: str, periods_ahead: int = 90):
    cache_key = _forecast_key(category, periods_ahead)
    if cache_key in _prediction_cache:
        return _prediction_cache[cache_key]

    rev_hist, rev_fc = _forecast_metric(category, "revenue", periods_ahead)
    qty_hist, qty_fc = _forecast_metric(category, "quantity", periods_ahead)

    result = (rev_hist, rev_fc, qty_hist, qty_fc)
    _prediction_cache[cache_key] = result
    return result


def forecast_product(category: str, product_name: str, periods_ahead: int = 90):
    cache_key = _forecast_key(category, periods_ahead, product_name)
    if cache_key in _prediction_cache:
        return _prediction_cache[cache_key]

    rev_hist, rev_fc = _forecast_metric(category, "revenue", periods_ahead, product_name)
    qty_hist, qty_fc = _forecast_metric(category, "quantity", periods_ahead, product_name)

    result = (rev_hist, rev_fc, qty_hist, qty_fc)
    _prediction_cache[cache_key] = result
    return result


def forecast_all_categories(categories: list[str], periods_ahead: int = 90):
    results = {}
    for cat in categories:
        results[cat] = forecast_category(cat, periods_ahead)
    return results


def forecast_products_for_category(category: str, periods_ahead: int = 90, top_k: int = TOP_K_PRODUCTS_FORECAST):
    results = {}
    for product_name in get_top_product_names(category, top_k):
        results[product_name] = forecast_product(category, product_name, periods_ahead)
    return results


def clear_cache():
    _model_cache.clear()
    _prediction_cache.clear()


def retrain_all(categories: list[str]):
    clear_cache()
    for cat in categories:
        for periods_ahead in (30, 90, 180, 365):
            forecast_category(cat, periods_ahead)
            for product_name in get_top_product_names(cat, TOP_K_PRODUCTS_FORECAST):
                forecast_product(cat, product_name, periods_ahead)
