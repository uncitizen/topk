export interface CategorySales {
  category: string;
  total_revenue: number;
  total_quantity: number;
  transaction_count: number;
}

export interface TrendPoint {
  period: string;
  revenue: number;
  quantity: number;
}

export interface ForecastPoint {
  period: string;
  predicted_revenue: number;
  lower_bound: number;
  upper_bound: number;
  predicted_quantity: number;
  quantity_lower_bound: number;
  quantity_upper_bound: number;
}

export interface CategoryForecast {
  category: string;
  forecast: ForecastPoint[];
  historical: TrendPoint[];
}

export interface ProductForecast {
  product_name: string;
  category: string;
  forecast: ForecastPoint[];
  historical: TrendPoint[];
}

export interface ProductSales {
  product_name: string;
  category: string;
  total_revenue: number;
  total_quantity: number;
  transaction_count: number;
  avg_unit_price: number;
}

export interface SummaryStats {
  total_revenue: number;
  total_quantity: number;
  total_transactions: number;
  top_category: string;
  top_category_revenue: number;
  top_category_quantity: number;
  period_label: string;
  growth_pct: number | null;
}

export type Period = 'week' | 'month' | 'quarter' | 'year';

export interface IngestRequest {
  category: string;
  product_name: string;
  quantity: number;
  unit_price: number;
}

export interface IngestResponse {
  trace_id: string;
  status: string;
}

export interface TraceStep {
  stage: string;
  timestamp: string;
  details?: Record<string, unknown>;
}

export interface TraceResponse {
  trace_id: string;
  steps: TraceStep[];
  current_stage: string;
  total_latency_ms: number | null;
}
