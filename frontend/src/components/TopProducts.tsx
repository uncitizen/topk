import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, Legend } from 'recharts';
import type { ProductSales } from '../types';

interface Props {
  category: string | null;
  products: ProductSales[];
  selectedProduct: string | null;
  onProductClick: (productName: string) => void;
  loading: boolean;
}

const REVENUE_COLORS = ['#2CA01C', '#34b522', '#45c733', '#5ad14a', '#6eda5f', '#82e474', '#0077C5', '#2196F3', '#42A5F5', '#64B5F6'];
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

function productFromEntry(entry: unknown): string | null {
  const name = (entry as Record<string, unknown>)?.product_name;
  return typeof name === 'string' ? name : null;
}

export default function TopProducts({
  category,
  products,
  selectedProduct,
  onProductClick,
  loading,
}: Props) {
  if (!category) {
    return (
      <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Top Products by Category</h3>
        <div className="h-80 flex items-center justify-center text-gray-400 text-center px-4">
          Click a category bar above to see top products
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
        <div className="h-6 bg-gray-200 rounded w-64 mb-6 animate-pulse" />
        <div className="h-80 bg-gray-50 rounded animate-pulse" />
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold text-gray-800 mb-1">
        Top Products &mdash; {category}
      </h3>
      <p className="text-xs text-gray-400 mb-4">
        Ranked by revenue · click a bar for product forecast on the right
      </p>
      <ResponsiveContainer width="100%" height={380}>
        <BarChart
          data={products}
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
            dataKey="product_name"
            width={150}
            tick={{ fontSize: 12, fill: '#374151' }}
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
              const name = productFromEntry(entry);
              if (name) onProductClick(name);
            }}
          >
            {products.map((entry, idx) => (
              <Cell
                key={entry.product_name}
                fill={selectedProduct === entry.product_name ? '#0077C5' : REVENUE_COLORS[idx % REVENUE_COLORS.length]}
                opacity={selectedProduct && selectedProduct !== entry.product_name ? 0.5 : 1}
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
              const name = productFromEntry(entry);
              if (name) onProductClick(name);
            }}
            opacity={selectedProduct ? 0.85 : 1}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
