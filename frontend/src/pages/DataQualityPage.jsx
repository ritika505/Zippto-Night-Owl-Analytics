import { useMemo } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  CopyX,
  Database,
  FileWarning,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import KpiCard from '../components/KpiCard';
import { Badge, DarkChartTooltip, ErrorBanner, LoadingSkeleton } from '../components/StateWidgets';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { useFilters } from '../context/FilterContext';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber } from '../utils/formatters';

export default function DataQualityPage() {
  const { searchQuery } = useFilters();
  const { colors } = useDashboardCustomization();
  const { data, loading, error, refetch } = useApiData(() => api.getDataQuality(), []);

  const filteredParity = useMemo(() => {
    const rows = data?.parity_checks || [];
    if (!searchQuery.trim()) return rows;
    const q = searchQuery.toLowerCase();
    return rows.filter((r) => String(r['Metric Name']).toLowerCase().includes(q));
  }, [data, searchQuery]);

  if (loading) return <LoadingSkeleton cards={4} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;

  const { summary, waterfall, checks, city_normalization, timestamp_conversion, refund_audit } = data;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          index={0}
          label="Raw Order Rows"
          value={formatNumber(summary.raw_rows)}
          icon={Database}
          accent="sky"
          subtext={`UTC stamped: ${formatNumber(summary.raw_utc_rows)}`}
        />
        <KpiCard
          index={1}
          label="Cleaned Delivered"
          value={formatNumber(summary.clean_rows)}
          icon={ShieldCheck}
          accent="green"
          subtext="100% FK & city matched"
        />
        <KpiCard
          index={2}
          label="Duplicates Removed"
          value={formatNumber(summary.duplicates_removed)}
          icon={CopyX}
          accent="amber"
          subtext="Exact + cross-system order_ids"
        />
        <KpiCard
          index={3}
          label="Refunds Isolated"
          value={formatNumber(summary.refund_transactions)}
          icon={RotateCcw}
          accent="violet"
          subtext={`${formatINR(refund_audit.total_refund_inr, { compact: true })} linked 1:1`}
        />
      </div>

      {/* Validation Status Checks */}
      <ChartCard title="Automated Quality Gate Results" subtitle="Live audit checks across cleaning, timestamps, linkage, and Python–SQL parity">
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {checks.map((c, idx) => (
            <div
              key={idx}
              className="rounded-xl border border-[#22304D] bg-[#0F172A]/80 p-3.5 flex flex-col gap-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[#F8FAFC] flex items-center gap-1.5">
                  {c.status === 'PASS' ? (
                    <CheckCircle2 className="w-4 h-4 text-[#22C55E] shrink-0" />
                  ) : c.status === 'WARNING' ? (
                    <AlertTriangle className="w-4 h-4 text-[#F59E0B] shrink-0" />
                  ) : (
                    <FileWarning className="w-4 h-4 text-[#EF4444] shrink-0" />
                  )}
                  {c.check}
                </span>
                <Badge tone={c.status === 'PASS' ? 'success' : c.status === 'WARNING' ? 'warning' : 'danger'}>
                  {c.status}
                </Badge>
              </div>
              <p className="text-xs text-[#94A3B8] leading-relaxed">{c.detail}</p>
            </div>
          ))}
        </div>
      </ChartCard>

      {/* Row Waterfall + Timestamp / Null Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Row-Count Cleaning Waterfall"
          subtitle="Step-by-step reconciliation from raw CSV to delivered base population"
          csvFilename="m1_row_waterfall.csv"
          csvRows={waterfall}
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={waterfall} margin={{ top: 8, right: 16, left: 6, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="step" stroke={colors.axisColor} fontSize={9.5} tickFormatter={(s) => s.slice(0, 14) + '…'} />
                <YAxis stroke={colors.axisColor} fontSize={10} domain={[300000, 345000]} tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                <Bar dataKey="rows_remaining" name="Remaining Rows" radius={[5, 5, 0, 0]}>
                  {waterfall.map((_, i) => (
                    <Cell key={i} fill={i === waterfall.length - 1 ? colors.positiveColor : colors.barColor} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <div className="space-y-4">
          <ChartCard
            title="Timestamp Conversion Summary"
            subtitle="Mixed UTC (legacy_pos) & naive IST (app) normalized to Asia/Kolkata"
            headerRight={<Clock className="w-4 h-4 text-[#38BDF8]" />}
          >
            <DataTable
              caption="Timestamp source systems"
              rows={timestamp_conversion}
              columns={[
                { key: 'source_system', label: 'Source System', isRowHeader: true },
                { key: 'is_utc_raw', label: 'Originally UTC', render: (v) => <Badge tone={v ? 'warning' : 'info'}>{v ? 'Yes (Z)' : 'No (IST)'}</Badge> },
                { key: 'delivered_rows', label: 'Delivered Rows', align: 'right', render: (v) => formatNumber(v) },
              ]}
            />
          </ChartCard>

          <div className="panel p-4 text-xs text-[#CBD5E1] grid grid-cols-2 sm:grid-cols-3 gap-3">
            <div>
              <p className="text-[#94A3B8]">Cancelled Excluded</p>
              <p className="text-base font-bold text-[#F8FAFC] tabular-nums">{formatNumber(summary.cancelled_excluded)}</p>
            </div>
            <div>
              <p className="text-[#94A3B8]">Raw Test Orders</p>
              <p className="text-base font-bold text-[#F8FAFC] tabular-nums">{formatNumber(summary.test_rows_raw)}</p>
            </div>
            <div>
              <p className="text-[#94A3B8]">Null Promo Codes</p>
              <p className="text-base font-bold text-[#F8FAFC] tabular-nums">{formatNumber(summary.null_promo_code)}</p>
            </div>
            <div>
              <p className="text-[#94A3B8]">Null Deliv Minutes</p>
              <p className="text-base font-bold text-[#F59E0B] tabular-nums">{formatNumber(summary.null_delivered_minutes)}</p>
            </div>
            <div>
              <p className="text-[#94A3B8]">+6h Night Crossings</p>
              <p className="text-base font-bold text-[#F8FAFC] tabular-nums">{formatNumber(refund_audit.night_boundary_crossings)}</p>
            </div>
            <div>
              <p className="text-[#94A3B8]">+6h Launch Crossings</p>
              <p className="text-base font-bold text-[#F8FAFC] tabular-nums">{formatNumber(refund_audit.launch_boundary_crossings)}</p>
            </div>
          </div>
        </div>
      </div>

      {/* City Normalization & Parity Report */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard
          title="City Normalization Mapping"
          subtitle="All 13 raw city spellings mapped to 4 canonical cities"
          csvFilename="city_normalization.csv"
          csvRows={city_normalization}
        >
          <DataTable
            caption="City spelling normalization"
            rows={city_normalization}
            columns={[
              { key: 'city_raw', label: 'Raw Value', isRowHeader: true },
              { key: 'city_canonical', label: 'Canonical City', render: (v) => <Badge tone="accent">{v}</Badge> },
              { key: 'delivered_rows', label: 'Delivered Rows', align: 'right', render: (v) => formatNumber(v) },
            ]}
          />
        </ChartCard>

        <ChartCard
          title={`Python–SQL Parity Report (${filteredParity.length} checks)`}
          subtitle="Exact equality for integers; |diff| ≤ 1e-4 for floating-point metrics"
          csvFilename="python_sql_validation_report.csv"
          csvRows={filteredParity}
        >
          <DataTable
            caption="Python vs DuckDB SQL parity table"
            rows={filteredParity}
            columns={[
              { key: 'Metric Name', label: 'Metric', isRowHeader: true },
              { key: 'Python Result', label: 'Python', align: 'right', render: (v) => (typeof v === 'number' ? v.toFixed(4) : v) },
              { key: 'SQL Result', label: 'SQL', align: 'right', render: (v) => (typeof v === 'number' ? v.toFixed(4) : v) },
              { key: 'Difference', label: 'Diff', align: 'right', render: (v) => (typeof v === 'number' ? v.toExponential(1) : v) },
              { key: 'Validation Status', label: 'Status', align: 'center', render: (v) => <Badge tone={v === 'PASS' ? 'success' : 'danger'}>{v}</Badge> },
            ]}
          />
        </ChartCard>
      </div>
    </div>
  );
}
