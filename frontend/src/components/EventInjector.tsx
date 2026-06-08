import { useState } from 'react';
import { ingestEvent } from '../api/client';

const CATEGORIES = [
  'Electronics', 'Clothing', 'Food & Beverage', 'Home & Garden',
  'Health & Beauty', 'Sports & Outdoors', 'Books & Media', 'Office Supplies',
];

interface Props {
  onTraceId: (id: string) => void;
}

export default function EventInjector({ onTraceId }: Props) {
  const [category, setCategory] = useState(CATEGORIES[0]);
  const [productName, setProductName] = useState('Wireless Earbuds');
  const [quantity, setQuantity] = useState(1);
  const [unitPrice, setUnitPrice] = useState(29.99);
  const [messageCount, setMessageCount] = useState(1);
  const [submitting, setSubmitting] = useState(false);
  const [lastTraceId, setLastTraceId] = useState<string | null>(null);
  const [progress, setProgress] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setProgress(messageCount > 1 ? `0 / ${messageCount}` : null);
    try {
      let lastRes = null;
      for (let i = 0; i < messageCount; i++) {
        lastRes = await ingestEvent({ category, product_name: productName, quantity, unit_price: unitPrice });
        if (messageCount > 1 && (i + 1) % Math.max(1, Math.floor(messageCount / 20)) === 0) {
          setProgress(`${i + 1} / ${messageCount}`);
        }
      }
      if (lastRes) {
        setLastTraceId(lastRes.trace_id);
        onTraceId(lastRes.trace_id);
      }
      setProgress(null);
    } finally {
      setSubmitting(false);
      setProgress(null);
    }
  };

  return (
    <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold text-gray-800 mb-1">Event Injector</h3>
      <p className="text-xs text-gray-400 mb-4">Publish a custom sale event to Kafka and track it</p>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#2CA01C]/30"
            >
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Product Name</label>
            <input
              type="text"
              value={productName}
              onChange={(e) => setProductName(e.target.value)}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#2CA01C]/30"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Quantity</label>
            <input
              type="number"
              min={1}
              value={quantity}
              onChange={(e) => setQuantity(parseInt(e.target.value) || 1)}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#2CA01C]/30"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Unit Price ($)</label>
            <input
              type="number"
              step="0.01"
              min={0.01}
              value={unitPrice}
              onChange={(e) => setUnitPrice(parseFloat(e.target.value) || 0)}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#2CA01C]/30"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Messages to Send</label>
            <input
              type="number"
              min={1}
              max={10000}
              value={messageCount}
              onChange={(e) => setMessageCount(Math.min(10000, Math.max(1, parseInt(e.target.value) || 1)))}
              className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#2CA01C]/30"
            />
          </div>
        </div>
        <div className="flex items-center justify-between">
          <button
            type="submit"
            disabled={submitting}
            className="px-4 py-2 bg-[#2CA01C] text-white rounded-lg text-sm font-medium hover:bg-[#1a7a10] disabled:opacity-50 transition-colors cursor-pointer"
          >
            {submitting
              ? (progress || 'Publishing...')
              : messageCount > 1 ? `Publish ${messageCount} to Kafka` : 'Publish to Kafka'}
          </button>
          {lastTraceId && (
            <span className="text-xs text-gray-400 font-mono truncate max-w-48">
              trace: {lastTraceId.slice(0, 8)}...
            </span>
          )}
        </div>
      </form>
    </div>
  );
}
