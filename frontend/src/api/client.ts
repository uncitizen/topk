import axios from 'axios';
import type { CategorySales, CategoryForecast, ProductForecast, SummaryStats, TrendPoint, ProductSales, Period, IngestRequest, IngestResponse, TraceResponse } from '../types';

const api = axios.create({ baseURL: '/api' });

export async function fetchCategories(): Promise<string[]> {
  const { data } = await api.get<string[]>('/categories');
  return data;
}

export async function fetchTopSales(period: Period): Promise<CategorySales[]> {
  const { data } = await api.get<CategorySales[]>('/top-sales', { params: { period } });
  return data;
}

export async function fetchTopProducts(category: string, period: Period): Promise<ProductSales[]> {
  const { data } = await api.get<ProductSales[]>('/top-products', { params: { category, period } });
  return data;
}

export async function fetchTrends(category: string, period: Period): Promise<TrendPoint[]> {
  const { data } = await api.get<TrendPoint[]>('/trends', { params: { category, period } });
  return data;
}

export async function fetchForecast(period: Period): Promise<CategoryForecast[]> {
  const { data } = await api.get<CategoryForecast[]>('/forecast', { params: { period } });
  return data;
}

export async function fetchProductForecasts(category: string, period: Period): Promise<ProductForecast[]> {
  const { data } = await api.get<ProductForecast[]>('/forecast/products', { params: { category, period } });
  return data;
}

export async function fetchProductForecast(category: string, productName: string, period: Period): Promise<ProductForecast> {
  const { data } = await api.get<ProductForecast>('/forecast/product', {
    params: { category, product_name: productName, period },
  });
  return data;
}

export async function fetchSummary(period: Period): Promise<SummaryStats> {
  const { data } = await api.get<SummaryStats>('/summary', { params: { period } });
  return data;
}

export async function ingestEvent(req: IngestRequest): Promise<IngestResponse> {
  const { data } = await api.post<IngestResponse>('/ingest', req);
  return data;
}

export async function fetchTrace(traceId: string): Promise<TraceResponse> {
  const { data } = await api.get<TraceResponse>(`/trace/${traceId}`);
  return data;
}
