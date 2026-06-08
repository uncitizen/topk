import type { SummaryStats } from '../types';

interface Props {
  stats: SummaryStats | null;
  loading: boolean;
}

function formatCurrency(val: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(val);
}

export default function SummaryCards({ stats, loading }: Props) {
  if (loading || !stats) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="bg-white rounded-xl p-6 shadow-sm border border-gray-100 animate-pulse">
            <div className="h-4 bg-gray-200 rounded w-24 mb-3" />
            <div className="h-8 bg-gray-200 rounded w-32" />
          </div>
        ))}
      </div>
    );
  }

  const cards = [
    {
      label: 'Total Revenue',
      value: formatCurrency(stats.total_revenue),
      sub: stats.period_label,
      color: 'text-[#2CA01C]',
    },
    {
      label: 'Units Sold',
      value: stats.total_quantity.toLocaleString(),
      sub: stats.period_label,
      color: 'text-[#F97316]',
    },
    {
      label: 'Top Category',
      value: stats.top_category,
      sub: `${formatCurrency(stats.top_category_revenue)} · ${stats.top_category_quantity.toLocaleString()} units`,
      color: 'text-[#2CA01C]',
    },
    {
      label: 'Growth',
      value: stats.growth_pct !== null ? `${stats.growth_pct > 0 ? '+' : ''}${stats.growth_pct}%` : 'N/A',
      sub: 'vs. previous period',
      color: stats.growth_pct !== null && stats.growth_pct >= 0 ? 'text-[#2CA01C]' : 'text-red-500',
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map((c) => (
        <div key={c.label} className="bg-white rounded-xl p-6 shadow-sm border border-gray-100 hover:shadow-md transition-shadow">
          <p className="text-sm text-gray-500 mb-1">{c.label}</p>
          <p className={`text-2xl font-bold ${c.color}`}>{c.value}</p>
          <p className="text-xs text-gray-400 mt-1">{c.sub}</p>
        </div>
      ))}
    </div>
  );
}
