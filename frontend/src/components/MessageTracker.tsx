import { useState, useEffect, useRef } from 'react';
import { fetchTrace } from '../api/client';
import type { TraceResponse } from '../types';

const STAGE_LABELS: Record<string, string> = {
  produced: 'Published to Kafka',
  raw_stored: 'Flink: Written to PostgreSQL',
  batch_rolled: 'Batch Aggregator: Rollups Computed',
  merged: 'Reconciled: Stream + Batch Merged',
  cached: 'Cached in Redis (Top-K Ready)',
};

const STAGE_ORDER = ['produced', 'raw_stored', 'batch_rolled', 'merged', 'cached'];

interface Props {
  traceId: string | null;
}

export default function MessageTracker({ traceId }: Props) {
  const [trace, setTrace] = useState<TraceResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [manualId, setManualId] = useState('');
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const activeId = traceId || manualId || null;

  useEffect(() => {
    if (traceId) setManualId('');
  }, [traceId]);

  useEffect(() => {
    if (!activeId) {
      setTrace(null);
      return;
    }

    const poll = async () => {
      setLoading(true);
      try {
        const data = await fetchTrace(activeId);
        setTrace(data);
      } finally {
        setLoading(false);
      }
    };

    poll();
    intervalRef.current = setInterval(poll, 3000);

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [activeId]);

  const reachedStages = new Set(trace?.steps.map((s) => s.stage) || []);

  return (
    <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold text-gray-800 mb-1">Message Tracker</h3>
      <p className="text-xs text-gray-400 mb-4">Track a sale event through the entire pipeline</p>

      {!traceId && (
        <div className="mb-4">
          <input
            type="text"
            placeholder="Paste a trace_id to track..."
            value={manualId}
            onChange={(e) => setManualId(e.target.value)}
            className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[#0077C5]/30"
          />
        </div>
      )}

      {activeId && (
        <div className="mb-3 flex items-center gap-2">
          <span className="text-xs text-gray-500">Tracking:</span>
          <code className="text-xs bg-gray-100 px-2 py-0.5 rounded font-mono">{activeId}</code>
          {loading && <span className="text-xs text-[#0077C5] animate-pulse">polling...</span>}
        </div>
      )}

      <div className="space-y-1">
        {STAGE_ORDER.map((stage, idx) => {
          const reached = reachedStages.has(stage);
          const step = trace?.steps.find((s) => s.stage === stage);
          const isLatest = trace?.current_stage === stage;

          return (
            <div key={stage} className="flex items-start gap-3">
              <div className="flex flex-col items-center">
                <div className={`w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                  reached
                    ? isLatest ? 'bg-[#0077C5] text-white ring-2 ring-[#0077C5]/30' : 'bg-[#2CA01C] text-white'
                    : 'bg-gray-200 text-gray-400'
                }`}>
                  {reached ? '\u2713' : idx + 1}
                </div>
                {idx < STAGE_ORDER.length - 1 && (
                  <div className={`w-0.5 h-6 ${reached ? 'bg-[#2CA01C]' : 'bg-gray-200'}`} />
                )}
              </div>
              <div className="flex-1 min-w-0 pb-2">
                <p className={`text-sm font-medium ${reached ? 'text-gray-800' : 'text-gray-400'}`}>
                  {STAGE_LABELS[stage] || stage}
                </p>
                {step && (
                  <p className="text-xs text-gray-400 font-mono truncate">
                    {new Date(step.timestamp).toLocaleTimeString()}
                    {step.details && ` — ${JSON.stringify(step.details)}`}
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {trace?.total_latency_ms != null && (
        <div className="mt-3 pt-3 border-t border-gray-100">
          <p className="text-xs text-gray-500">
            End-to-end latency: <span className="font-semibold text-[#2CA01C]">{trace.total_latency_ms.toFixed(0)}ms</span>
          </p>
        </div>
      )}
    </div>
  );
}
