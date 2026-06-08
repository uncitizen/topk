from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class CategorySales(BaseModel):
    category: str
    total_revenue: float
    total_quantity: int
    transaction_count: int


class ProductSales(BaseModel):
    product_name: str
    category: str
    total_revenue: float
    total_quantity: int
    transaction_count: int
    avg_unit_price: float


class TrendPoint(BaseModel):
    period: str
    revenue: float
    quantity: int


class ForecastPoint(BaseModel):
    period: str
    predicted_revenue: float
    lower_bound: float
    upper_bound: float
    predicted_quantity: int
    quantity_lower_bound: int
    quantity_upper_bound: int


class CategoryForecast(BaseModel):
    category: str
    forecast: list[ForecastPoint]
    historical: list[TrendPoint]


class ProductForecast(BaseModel):
    product_name: str
    category: str
    forecast: list[ForecastPoint]
    historical: list[TrendPoint]


class SummaryStats(BaseModel):
    total_revenue: float
    total_quantity: int
    total_transactions: int
    top_category: str
    top_category_revenue: float
    top_category_quantity: int
    period_label: str
    growth_pct: Optional[float] = None


class IngestRequest(BaseModel):
    category: str
    product_name: str
    quantity: int = 1
    unit_price: float


class IngestResponse(BaseModel):
    trace_id: str
    status: str


class TraceStep(BaseModel):
    stage: str
    timestamp: str
    details: Optional[dict] = None


class TraceResponse(BaseModel):
    trace_id: str
    steps: list[TraceStep]
    current_stage: str
    total_latency_ms: Optional[float] = None
