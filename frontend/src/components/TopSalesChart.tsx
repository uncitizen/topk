import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, Legend } from 'recharts';
import type { CategorySales } from '../types';

interface Props {
  data: CategorySales[];
  loading: boolean;
  onCategoryClick: (category: string) => void;
  selectedCategory: string | null;
}

const REVENUE_COLORS = ['#2CA01C', '#34b522', '#45c733', '#5ad14a', '#0077C5', '#2196F3', '#42A5F5', '#64B5F6'];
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

export default function TopSalesChart({ data, loading, onCategoryClick, selectedCategory }: Props) {
  if (loading) {
    return (
      <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
        <div className="h-6 bg-gray-200 rounded w-48 mb-6 animate-pulse" />
        <div className="h-80 bg-gray-50 rounded animate-pulse" />
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold text-gray-800 mb-1">Top Sales by Category</h3>
      <p className="text-xs text-gray-400 mb-4">Ranked by revenue · orange bars show units sold</p>
      <ResponsiveContainer width="100%" height={380}>
        <BarChart
          data={data}
          layout="vertical"
          margin={{ left: 20, right: 30, top: 5, bottom: 5 }}
          barGap={2}
          barCategoryGap="18%"
        >
          <XAxis
            xAxisId="revenue"
            type="number"
            orientation="bottom"
            tickFormatter={formatCurrency}
            tick={{ fontSize: 12, fill: '#6b7280' }}
          />
          <XAxis
            xAxisId="quantity"
            type="number"
            orientation="top"
            tickFormatter={formatUnits}
            tick={{ fontSize: 12, fill: QUANTITY_COLOR }}
            axisLine={{ stroke: QUANTITY_COLOR }}
            tickLine={{ stroke: QUANTITY_COLOR }}
          />
          <YAxis
            type="category"
            dataKey="category"
            width={130}
            tick={{ fontSize: 13, fill: '#374151' }}
          />
          <Tooltip
            formatter={(value, name) => {
              const num = Number(value ?? 0);
              if (name === 'Revenue') return [formatCurrency(num), 'Revenue'];
              if (name === 'Units') return [num.toLocaleString(), 'Units'];
              return [value, name];
            }}
            contentStyle={{ borderRadius: 8, border: '1px solid #e5e7eb', fontSize: 13 }}
          />
          <Legend />
          <Bar
            xAxisId="revenue"
            dataKey="total_revenue"
            name="Revenue"
            radius={[0, 4, 4, 0]}
            barSize={14}
            cursor="pointer"
            onClick={(entry) => {
              const cat = (entry as unknown as Record<string, unknown>)?.category as string;
              if (cat) onCategoryClick(cat);
            }}
          >
            {data.map((entry, idx) => (
              <Cell
                key={entry.category}
                fill={selectedCategory === entry.category ? '#0077C5' : REVENUE_COLORS[idx % REVENUE_COLORS.length]}
                opacity={selectedCategory && selectedCategory !== entry.category ? 0.5 : 1}
              />
            ))}
          </Bar>
          <Bar
            xAxisId="quantity"
            dataKey="total_quantity"
            name="Units"
            fill={QUANTITY_COLOR}
            radius={[0, 4, 4, 0]}
            barSize={14}
            cursor="pointer"
            onClick={(entry) => {
              const cat = (entry as unknown as Record<string, unknown>)?.category as string;
              if (cat) onCategoryClick(cat);
            }}
            opacity={selectedCategory ? 0.85 : 1}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
