import {
  ComposedChart, Area, Line, XAxis, YAxis, Tooltip,
  ResponsiveContainer, CartesianGrid, Legend,
} from 'recharts';
import type { CategoryForecast, ProductForecast } from '../types';

type ForecastData = CategoryForecast | ProductForecast;

interface Props {
  data: ForecastData | null;
  loading: boolean;
}

const QUANTITY_COLOR = '#F97316';

function formatCurrency(val: number): string {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(0)}K`;
  return `$${val.toFixed(0)}`;
}

function formatUnits(val: number): string {
  if (val >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 1_000) return `${(val / 1_000).toFixed(1)}K`;
  return val.toLocaleString();
}

function isProductForecast(data: ForecastData): data is ProductForecast {
  return 'product_name' in data;
}

const TOOLTIP_LABELS: Record<string, string> = {
  actual: 'Actual Revenue',
  forecast: 'Revenue Forecast',
  actualQuantity: 'Actual Units',
  forecastQuantity: 'Units Forecast',
};

export default function TrendChart({ data, loading }: Props) {
  if (loading) {
    return (
      <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
        <div className="h-6 bg-gray-200 rounded w-64 mb-6 animate-pulse" />
        <div className="h-80 bg-gray-50 rounded animate-pulse" />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Trend &amp; Forecast</h3>
        <div className="h-80 flex items-center justify-center text-gray-400 text-center px-4">
          Click a category bar for category forecast, or a product bar for product forecast
        </div>
      </div>
    );
  }

  const title = isProductForecast(data)
    ? `${data.product_name} — ${data.category}`
    : data.category;

  const merged = [
    ...data.historical.map((h) => ({
      period: h.period,
      actual: h.revenue,
      actualQuantity: h.quantity,
      forecast: null as number | null,
      forecastQuantity: null as number | null,
      upper: null as number | null,
      lower: null as number | null,
      quantityUpper: null as number | null,
      quantityLower: null as number | null,
    })),
    ...data.forecast.map((f) => ({
      period: f.period,
      actual: null as number | null,
      actualQuantity: null as number | null,
      forecast: f.predicted_revenue,
      forecastQuantity: f.predicted_quantity,
      upper: f.upper_bound,
      lower: f.lower_bound,
      quantityUpper: f.quantity_upper_bound,
      quantityLower: f.quantity_lower_bound,
    })),
  ];

  const histCount = data.historical.length;
  const showFrom = Math.max(0, histCount - 18);
  const visible = merged.slice(showFrom);

  return (
    <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold text-gray-800 mb-1">
        {title} &mdash; Trend &amp; Forecast
      </h3>
      <p className="text-xs text-gray-400 mb-4">
        Green/blue = revenue · orange = units sold (Prophet ML predictions)
      </p>
      <ResponsiveContainer width="100%" height={380}>
        <ComposedChart data={visible} margin={{ left: 10, right: 10, top: 10, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis
            dataKey="period"
            tick={{ fontSize: 11, fill: '#6b7280' }}
            interval="preserveStartEnd"
            angle={-30}
            textAnchor="end"
            height={55}
          />
          <YAxis
            yAxisId="revenue"
            tickFormatter={formatCurrency}
            tick={{ fontSize: 12, fill: '#6b7280' }}
          />
          <YAxis
            yAxisId="quantity"
            orientation="right"
            tickFormatter={formatUnits}
            tick={{ fontSize: 12, fill: QUANTITY_COLOR }}
            axisLine={{ stroke: QUANTITY_COLOR }}
            tickLine={{ stroke: QUANTITY_COLOR }}
          />
          <Tooltip
            formatter={(value, name) => {
              const num = Number(value ?? 0);
              const label = TOOLTIP_LABELS[String(name)] ?? String(name);
              const isUnits = String(name).toLowerCase().includes('quantity');
              return [isUnits ? num.toLocaleString() : formatCurrency(num), label];
            }}
            contentStyle={{ borderRadius: 8, border: '1px solid #e5e7eb', fontSize: 13 }}
          />
          <Legend />
          <Area yAxisId="revenue" type="monotone" dataKey="upper" stroke="none" fill="#0077C5" fillOpacity={0.08} name="Revenue Confidence" connectNulls={false} />
          <Area yAxisId="revenue" type="monotone" dataKey="lower" stroke="none" fill="#ffffff" fillOpacity={1} name="" legendType="none" connectNulls={false} />
          <Area yAxisId="quantity" type="monotone" dataKey="quantityUpper" stroke="none" fill={QUANTITY_COLOR} fillOpacity={0.12} name="Units Confidence" connectNulls={false} />
          <Area yAxisId="quantity" type="monotone" dataKey="quantityLower" stroke="none" fill="#ffffff" fillOpacity={1} name="" legendType="none" connectNulls={false} />
          <Line yAxisId="revenue" type="monotone" dataKey="actual" stroke="#2CA01C" strokeWidth={2.5} dot={{ r: 3, fill: '#2CA01C' }} name="Actual Revenue" connectNulls={false} />
          <Line yAxisId="revenue" type="monotone" dataKey="forecast" stroke="#0077C5" strokeWidth={2.5} strokeDasharray="8 4" dot={{ r: 3, fill: '#0077C5' }} name="Revenue Forecast" connectNulls={false} />
          <Line yAxisId="quantity" type="monotone" dataKey="actualQuantity" stroke={QUANTITY_COLOR} strokeWidth={2.5} dot={{ r: 3, fill: QUANTITY_COLOR }} name="Actual Units" connectNulls={false} />
          <Line yAxisId="quantity" type="monotone" dataKey="forecastQuantity" stroke={QUANTITY_COLOR} strokeWidth={2.5} strokeDasharray="8 4" dot={{ r: 3, fill: QUANTITY_COLOR }} name="Units Forecast" connectNulls={false} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
