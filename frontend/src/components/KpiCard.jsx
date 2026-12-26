import { motion } from 'framer-motion';
import { TrendingDown, TrendingUp } from 'lucide-react';

/** Crisp SaaS KPI Card matching the ZIPPTO NIGHT OWL design system. */
export default function KpiCard({
  label,
  value,
  subtext,
  icon: Icon,
  accent = 'violet',
  deltaPct = null,
  deltaLabel = '',
  invertDelta = false,
  index = 0,
}) {
  const accentMap = {
    violet: 'text-[#8B5CF6] bg-[#8B5CF6]/10 border-[#8B5CF6]/25',
    sky: 'text-[#38BDF8] bg-[#38BDF8]/10 border-[#38BDF8]/25',
    green: 'text-[#22C55E] bg-[#22C55E]/10 border-[#22C55E]/25',
    amber: 'text-[#F59E0B] bg-[#F59E0B]/10 border-[#F59E0B]/25',
    red: 'text-[#EF4444] bg-[#EF4444]/10 border-[#EF4444]/25',
  };

  const hasDelta = deltaPct !== null && deltaPct !== undefined && !Number.isNaN(Number(deltaPct));
  const positive = hasDelta && Number(deltaPct) >= 0;
  const good = hasDelta ? (invertDelta ? !positive : positive) : false;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, delay: Math.min(index * 0.04, 0.24) }}
      className="panel p-4 sm:p-5 flex flex-col justify-between gap-3 hover:border-[var(--border-strong)] hover:bg-[var(--bg-card-hover)] transition-colors"
    >
      <div className="flex items-start justify-between gap-3">
        <p className="text-xs font-medium uppercase tracking-wider text-[#94A3B8]">
          {label}
        </p>
        {Icon && (
          <div className={`p-2 rounded-lg border shrink-0 ${accentMap[accent] || accentMap.violet}`}>
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>

      <div>
        <p className="text-2xl sm:text-[26px] font-bold tracking-tight text-[#F8FAFC] tabular-nums leading-tight">
          {value}
        </p>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
          {hasDelta && (
            <span
              className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded font-medium tabular-nums ${
                good
                  ? 'bg-[#22C55E]/15 text-[#22C55E]'
                  : 'bg-[#EF4444]/15 text-[#EF4444]'
              }`}
            >
              {positive ? (
                <TrendingUp className="w-3 h-3" />
              ) : (
                <TrendingDown className="w-3 h-3" />
              )}
              {positive ? '+' : ''}
              {Number(deltaPct).toFixed(1)}%
            </span>
          )}
          {(deltaLabel || subtext) && (
            <span className="text-[#94A3B8] truncate">{deltaLabel || subtext}</span>
          )}
        </div>
      </div>
    </motion.div>
  );
}
