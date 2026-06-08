import type { CategoryForecast } from '../types';

interface Props {
  forecasts: CategoryForecast[];
  loading: boolean;
}

function formatCurrency(val: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(val);
}

export default function ForecastCards({ forecasts, loading }: Props) {
  if (loading) {
    return (
      <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
        <div className="h-6 bg-gray-200 rounded w-56 mb-4 animate-pulse" />
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="h-12 bg-gray-50 rounded animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  const ranked = forecasts
    .map((f) => {
      const nextPeriodRevenue = f.forecast.length > 0 ? f.forecast[0].predicted_revenue : 0;
      const lastActual = f.historical.length > 0 ? f.historical[f.historical.length - 1].revenue : 0;
      const growth = lastActual > 0 ? ((nextPeriodRevenue - lastActual) / lastActual) * 100 : 0;
      return { category: f.category, predicted: nextPeriodRevenue, growth };
    })
    .sort((a, b) => b.predicted - a.predicted);

  return (
    <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold text-gray-800 mb-1">Predicted Top Categories</h3>
      <p className="text-xs text-gray-400 mb-4">ML-forecasted revenue for the next period</p>
      <div className="space-y-3">
        {ranked.map((item, idx) => (
          <div
            key={item.category}
            className="flex items-center justify-between p-3 rounded-lg bg-gray-50 hover:bg-gray-100 transition-colors"
          >
            <div className="flex items-center gap-3">
              <span className={`w-7 h-7 rounded-full flex items-center justify-center text-sm font-bold text-white ${
                idx === 0 ? 'bg-[#2CA01C]' : idx === 1 ? 'bg-[#45c733]' : idx === 2 ? 'bg-[#0077C5]' : 'bg-gray-400'
              }`}>
                {idx + 1}
              </span>
              <span className="font-medium text-gray-700">{item.category}</span>
            </div>
            <div className="text-right">
              <p className="font-semibold text-gray-800">{formatCurrency(item.predicted)}</p>
              <p className={`text-xs ${item.growth >= 0 ? 'text-[#2CA01C]' : 'text-red-500'}`}>
                {item.growth >= 0 ? '+' : ''}{item.growth.toFixed(1)}%
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
