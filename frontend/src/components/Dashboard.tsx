import { useState, useEffect, useCallback } from 'react';
import type { Period, CategorySales, CategoryForecast, ProductForecast, SummaryStats, ProductSales } from '../types';
import { fetchTopSales, fetchForecast, fetchSummary, fetchTopProducts, fetchProductForecast } from '../api/client';
import TimeSelector from './TimeSelector';
import SummaryCards from './SummaryCards';
import TopSalesChart from './TopSalesChart';
import TopProducts from './TopProducts';
import TrendChart from './TrendChart';
import ForecastCards from './ForecastCards';
import EventInjector from './EventInjector';
import MessageTracker from './MessageTracker';

export default function Dashboard() {
  const [period, setPeriod] = useState<Period>('month');
  const [topSales, setTopSales] = useState<CategorySales[]>([]);
  const [forecasts, setForecasts] = useState<CategoryForecast[]>([]);
  const [summary, setSummary] = useState<SummaryStats | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedProduct, setSelectedProduct] = useState<string | null>(null);
  const [products, setProducts] = useState<ProductSales[]>([]);
  const [productForecast, setProductForecast] = useState<ProductForecast | null>(null);
  const [loadingSales, setLoadingSales] = useState(true);
  const [loadingForecast, setLoadingForecast] = useState(true);
  const [loadingSummary, setLoadingSummary] = useState(true);
  const [loadingProducts, setLoadingProducts] = useState(false);
  const [loadingProductForecast, setLoadingProductForecast] = useState(false);
  const [activeTraceId, setActiveTraceId] = useState<string | null>(null);

  const loadData = useCallback(async (p: Period) => {
    setLoadingSales(true);
    setLoadingSummary(true);
    setLoadingForecast(true);

    try {
      const [salesData, summaryData] = await Promise.all([
        fetchTopSales(p),
        fetchSummary(p),
      ]);
      setTopSales(salesData);
      setSummary(summaryData);
    } catch {
      /* API may not be ready yet during startup */
    }
    setLoadingSales(false);
    setLoadingSummary(false);

    try {
      const forecastData = await fetchForecast(p);
      setForecasts(forecastData);
    } catch {
      /* Forecast may fail if no data yet */
    }
    setLoadingForecast(false);
  }, []);

  useEffect(() => {
    loadData(period);
    const interval = setInterval(() => loadData(period), 30000);
    return () => clearInterval(interval);
  }, [period, loadData]);

  useEffect(() => {
    if (!selectedCategory) {
      setProducts([]);
      setSelectedProduct(null);
      setProductForecast(null);
      return;
    }
    setLoadingProducts(true);
    fetchTopProducts(selectedCategory, period)
      .then((productData) => {
        setProducts(productData);
        setSelectedProduct(null);
        setProductForecast(null);
        setLoadingProducts(false);
      })
      .catch(() => setLoadingProducts(false));
  }, [selectedCategory, period]);

  useEffect(() => {
    if (!selectedCategory || !selectedProduct) {
      setProductForecast(null);
      return;
    }
    setLoadingProductForecast(true);
    fetchProductForecast(selectedCategory, selectedProduct, period)
      .then((data) => {
        setProductForecast(data);
        setLoadingProductForecast(false);
      })
      .catch(() => setLoadingProductForecast(false));
  }, [selectedCategory, selectedProduct, period]);

  const handlePeriodChange = (p: Period) => {
    setPeriod(p);
    setSelectedCategory(null);
    setSelectedProduct(null);
  };

  const handleCategoryClick = (cat: string) => {
    setSelectedCategory(cat);
    setSelectedProduct(null);
    setProductForecast(null);
  };

  const handleProductClick = (productName: string) => {
    setSelectedProduct(productName);
  };

  const selectedCategoryForecast = selectedCategory && !selectedProduct
    ? forecasts.find((f) => f.category === selectedCategory) ?? null
    : null;

  const trendData = selectedProduct ? productForecast : selectedCategoryForecast;
  const showTrend = selectedCategory !== null;

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-[#2CA01C] rounded-lg flex items-center justify-center">
              <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
              </svg>
            </div>
            <div>
              <h1 className="text-xl font-bold text-gray-900">QuickBooks Commerce</h1>
              <p className="text-xs text-gray-500">Top Sales by Category</p>
            </div>
          </div>
          <TimeSelector value={period} onChange={handlePeriodChange} />
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        <SummaryCards stats={summary} loading={loadingSummary} />

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2">
            <TopSalesChart
              data={topSales}
              loading={loadingSales}
              onCategoryClick={handleCategoryClick}
              selectedCategory={selectedCategory}
            />
          </div>
          <div>
            <ForecastCards forecasts={forecasts} loading={loadingForecast} />
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <TopProducts
            category={selectedCategory}
            products={products}
            selectedProduct={selectedProduct}
            onProductClick={handleProductClick}
            loading={loadingProducts}
          />
          <TrendChart
            data={showTrend ? trendData : null}
            loading={showTrend && (selectedProduct ? loadingProductForecast : loadingForecast)}
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <EventInjector onTraceId={setActiveTraceId} />
          <MessageTracker traceId={activeTraceId} />
        </div>
      </main>
    </div>
  );
}
