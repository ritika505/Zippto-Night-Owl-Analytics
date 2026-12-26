import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';

export function LoadingSkeleton({ cards = 6 }) {
  return (
    <div className="space-y-5 animate-pulse" role="status" aria-label="Loading analytics data">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {Array.from({ length: cards }).map((_, i) => (
          <div key={i} className="panel p-5 h-28 bg-[#151F35]">
            <div className="h-3 w-28 bg-[#22304D] rounded" />
            <div className="h-7 w-36 bg-[#22304D] rounded mt-4" />
            <div className="h-3 w-24 bg-[#22304D] rounded mt-3" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel h-72 bg-[#151F35]" />
        <div className="panel h-72 bg-[#151F35]" />
      </div>
    </div>
  );
}

export function ErrorBanner({ message, onRetry }) {
  return (
    <div className="panel p-6 border-[#EF4444]/40 bg-[#EF4444]/10 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-[#EF4444] shrink-0 mt-0.5" />
        <div>
          <h4 className="text-sm font-semibold text-[#F8FAFC]">Unable to Load Analytics</h4>
          <p className="text-xs text-[#CBD5E1] mt-1">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-[#151F35] hover:bg-[#1E2B48] border border-[#22304D] text-[#F8FAFC] shrink-0"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title = 'No matching data', message = 'Try broadening or resetting your filters.' }) {
  return (
    <div className="panel p-10 text-center flex flex-col items-center justify-center gap-2">
      <Inbox className="w-8 h-8 text-[#94A3B8]" />
      <h4 className="text-sm font-semibold text-[#F8FAFC]">{title}</h4>
      <p className="text-xs text-[#94A3B8] max-w-md">{message}</p>
    </div>
  );
}

export function Badge({ tone = 'neutral', children }) {
  const styles = {
    success: 'bg-[#22C55E]/15 text-[#22C55E] border-[#22C55E]/30',
    warning: 'bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/30',
    danger: 'bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/30',
    info: 'bg-[#38BDF8]/15 text-[#38BDF8] border-[#38BDF8]/30',
    accent: 'bg-[#8B5CF6]/15 text-[#A78BFA] border-[#8B5CF6]/30',
    neutral: 'bg-[var(--bg-inset)] text-[var(--text-secondary)] border-[var(--border-subtle)]',
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap ${
        styles[tone] || styles.neutral
      }`}
    >
      {children}
    </span>
  );
}

/** Theme-aware custom tooltip for Recharts. */
export function DarkChartTooltip({ active, payload, label, valueFormatter }) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="rounded-lg border border-[var(--border-strong)] bg-[var(--bg-card)] px-3 py-2.5 shadow-xl text-xs">
      {label !== undefined && label !== null && (
        <p className="font-semibold text-[var(--text-main)] mb-1.5 border-b border-[var(--border-subtle)] pb-1">
          {String(label)}
        </p>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-[var(--text-muted)]">
              <span
                className="w-2 h-2 rounded-full inline-block"
                style={{ backgroundColor: entry.color || entry.fill || '#8B5CF6' }}
              />
              {entry.name}
            </span>
            <span className="font-semibold text-[var(--text-main)] tabular-nums">
              {valueFormatter ? valueFormatter(entry.value, entry.name, entry.payload) : entry.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
