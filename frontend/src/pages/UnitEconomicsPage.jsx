import { useMemo } from 'react';
import {
  AlertTriangle,
  CircleDollarSign,
  Package,
  Store,
  Truck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import KpiCard from '../components/KpiCard';
import { Badge, DarkChartTooltip, EmptyState, ErrorBanner, LoadingSkeleton } from '../components/StateWidgets';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { useFilters } from '../context/FilterContext';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber, formatPct } from '../utils/formatters';

export default function UnitEconomicsPage() {
  const { filters, searchQuery } = useFilters();
  const { colors } = useDashboardCustomization();
  const { data, loading, error, refetch } = useApiData(
    () => api.getUnitEconomics(filters),
    [JSON.stringify({ city: filters.city, start_date: filters.start_date, end_date: filters.end_date, week: filters.week, experiment_group: filters.experiment_group })]
  );

  const filteredStores = useMemo(() => {
    const rows = data?.by_store || [];
    if (!searchQuery.trim()) return rows;
    const q = searchQuery.toLowerCase();
    return rows.filter(
      (r) =>
        String(r.store_id).toLowerCase().includes(q) ||
        String(r.city).toLowerCase().includes(q)
    );
  }, [data, searchQuery]);

  if (loading) return <LoadingSkeleton cards={4} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;
  if (!data || data.night_summary.orders === 0) return <EmptyState title="No night orders in selected filter" />;

  const { night_summary: ns, day_summary: ds, store_night_audit: sn, waterfall, by_city, weekly_trajectory, hourly_costs, refund_sensitivity, formula_notes } = data;

  // Build stacked floating waterfall bars for Recharts
  let running = 0;
  const waterfallData = waterfall.map((item) => {
    if (item.type === 'subtotal' || item.type === 'total') {
      running = item.per_order;
      return {
        ...item,
        base: Math.min(0, item.per_order),
        delta: Math.abs(item.per_order),
        fill: item.per_order >= 0 ? '#38BDF8' : '#EF4444',
      };
    }
    const start = running;
    const end = running + item.per_order;
    running = end;
    return {
      ...item,
      base: Math.min(start, end),
      delta: Math.abs(item.per_order),
      fill: item.per_order >= 0 ? '#22C55E' : '#EF4444',
    };
  });

  const bandCompare = [
    { metric: 'Net Rev / Ord', Night: ns.net_revenue / Math.max(1, ns.orders), Day: ds.net_revenue / Math.max(1, ds.orders) },
    { metric: 'Rider / Ord', Night: ns.rider_cost / Math.max(1, ns.orders), Day: ds.rider_cost / Math.max(1, ds.orders) },
    { metric: 'Pkg / Ord', Night: ns.packaging_cost / Math.max(1, ns.orders), Day: ds.packaging_cost / Math.max(1, ds.orders) },
    { metric: 'Store / Ord', Night: ns.store_cost / Math.max(1, ns.orders), Day: 0 },
    { metric: 'CM / Ord', Night: ns.cm_per_order || 0, Day: ds.cm_per_order || 0 },
  ];

  return (
    <div className="space-y-6">
      {/* KPI cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          index={0}
          label="Night CM / Order"
          value={formatINR(ns.cm_per_order, { decimals: 2 })}
          icon={CircleDollarSign}
          accent={ns.cm_per_order < 0 ? 'red' : 'green'}
          subtext={`Pre-store: ${formatINR(ns.cm_before_store_per_order, { decimals: 2 })} / ord`}
        />
        <KpiCard
          index={1}
          label="Night Rider Cost"
          value={formatINR(ns.rider_cost, { compact: true })}
          icon={Truck}
          accent="amber"
          subtext={`${formatINR(ns.rider_cost / Math.max(1, ns.orders), { decimals: 2 })} per night order`}
        />
        <KpiCard
          index={2}
          label="Packaging Cost"
          value={formatINR(ns.packaging_cost, { compact: true })}
          icon={Package}
          accent="sky"
          subtext={`${formatINR(ns.packaging_cost / Math.max(1, ns.orders), { decimals: 2 })} per order`}
        />
        <KpiCard
          index={3}
          label="Fixed Night Store Cost"
          value={formatINR(ns.store_cost, { compact: true })}
          icon={Store}
          accent="violet"
          subtext={`${sn.total_store_nights} store-nights · ${sn.zero_order_store_nights} zero-order`}
        />
      </div>

      {/* Zero-order store-night audit badge */}
      <div className="panel p-4 flex flex-wrap items-center justify-between gap-3 border-[#8B5CF6]/30">
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />
          <div className="text-xs text-[#CBD5E1]">
            <strong className="text-[#F8FAFC]">Zero-Order Store-Night Accounting:</strong>{' '}
            Spine tracks all <strong>{formatNumber(sn.total_store_nights)}</strong> store-nights (₹{formatNumber(sn.cost_per_store_night)}/night).
            Found <strong>{sn.zero_order_store_nights}</strong> zero-order store-nights ({formatINR(sn.zero_order_cost)} unallocated burn).{' '}
            <span className="text-[#94A3B8]">Mode: {sn.mode}.</span>
          </div>
        </div>
        <Badge tone="accent">Base CM: {formatINR(ns.cm_total, { compact: true })}</Badge>
      </div>

      {/* Waterfall + Day vs Night */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard
          title="Night Contribution Margin Waterfall (₹ / Order)"
          subtitle="From goods margin & delivery fee down to fixed-cost-adjusted CM"
          csvFilename="night_margin_waterfall.csv"
          csvRows={waterfall}
        >
          <div className="h-[310px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={waterfallData} margin={{ top: 12, right: 12, left: 0, bottom: 28 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="label" stroke={colors.axisColor} fontSize={10} interval={0} angle={-22} textAnchor="end" height={56} />
                <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke={colors.axisColor} />
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload || !payload.length) return null;
                    const item = payload[0].payload;
                    return (
                      <div className="rounded-lg border border-[#334873] bg-[#0F172A] px-3 py-2 text-xs shadow-xl">
                        <p className="font-semibold text-[#F8FAFC]">{item.label}</p>
                        <p className="text-[#CBD5E1] mt-1 tabular-nums">
                          Per Order: <strong>{formatINR(item.per_order, { decimals: 2 })}</strong>
                        </p>
                        <p className="text-[#94A3B8] tabular-nums">
                          Total: {formatINR(item.total, { decimals: 0 })}
                        </p>
                      </div>
                    );
                  }}
                />
                <Bar dataKey="base" stackId="wf" fill="transparent" />
                <Bar dataKey="delta" stackId="wf" radius={[4, 4, 4, 4]}>
                  {waterfallData.map((d, i) => (
                    <Cell key={i} fill={d.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Night vs Day Per-Order Economics"
          subtitle="Direct comparison of revenue, rider, packaging, store cost & CM"
        >
          <div className="h-[310px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bandCompare} margin={{ top: 12, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="metric" stroke={colors.axisColor} fontSize={11} />
                <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke={colors.axisColor} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 2 })} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Night" fill={colors.nightColor} radius={[5, 5, 0, 0]} />
                <Bar dataKey="Day" fill={colors.dayColor} radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* City break-even & weekly trajectory */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="City Utilization vs Break-Even"
          subtitle="Orders per store-night required to cover ₹2,300 fixed shift cost"
          csvFilename="city_unit_economics.csv"
          csvRows={by_city}
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={by_city} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="city" stroke={colors.axisColor} fontSize={11} />
                <YAxis stroke={colors.axisColor} fontSize={11} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v, 1)} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="orders_per_store_night" name="Actual / Store-Night" fill={colors.barColor} radius={[5, 5, 0, 0]} />
                <Bar dataKey="breakeven_orders_per_sn" name="Break-Even Needed" fill="#475569" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Weekly Night CM / Order Trajectory"
          subtitle="Post-launch weekly margin trend (Weeks 9–16)"
          csvFilename="weekly_night_cm.csv"
          csvRows={weekly_trajectory}
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={weekly_trajectory} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} />
                <XAxis dataKey="week_num" stroke={colors.axisColor} fontSize={11} tickFormatter={(w) => `W${w}`} />
                <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke={colors.negativeColor} strokeDasharray="4 4" />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 2 })} />} />
                <Line type="monotone" dataKey="cm_per_order" name="CM / Order" stroke={colors.lineColor} strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Store table */}
      <ChartCard
        title="Night-Enabled Store Profitability (16 Stores)"
        subtitle="Use the top-bar search to filter by store ID or city"
        csvFilename="store_night_profitability.csv"
        csvRows={filteredStores}
      >
        <DataTable
          caption="Store-level night profitability"
          rows={filteredStores}
          columns={[
            { key: 'store_id', label: 'Store', isRowHeader: true },
            { key: 'city', label: 'City' },
            { key: 'night_orders', label: 'Orders', align: 'right', render: (v) => formatNumber(v) },
            { key: 'avg_night_orders_per_night', label: 'Ord/Night', align: 'right', render: (v) => formatNumber(v, 1) },
            { key: 'night_net_revenue', label: 'Net Rev', align: 'right', render: (v) => formatINR(v, { compact: true }) },
            { key: 'night_fixed_cost', label: 'Fixed Cost', align: 'right', render: (v) => formatINR(v, { compact: true }) },
            {
              key: 'night_cm',
              label: 'Total CM',
              align: 'right',
              render: (v) => (
                <span className={v >= 0 ? 'text-[#22C55E] font-semibold' : 'text-[#EF4444] font-semibold'}>
                  {formatINR(v, { decimals: 0 })}
                </span>
              ),
            },
            {
              key: 'night_cm_per_order',
              label: 'CM / Ord',
              align: 'right',
              render: (v) => (
                <Badge tone={v >= 0 ? 'success' : v < -25 ? 'danger' : 'warning'}>
                  {formatINR(v, { decimals: 2 })}
                </Badge>
              ),
            },
            { key: 'night_on_time_pct', label: 'SLA %', align: 'right', render: (v) => formatPct(v, 1) },
          ]}
        />
      </ChartCard>

      {/* Refund sensitivity + Formula explanation + Hourly costs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Hourly Operating Variable Cost"
          subtitle="Total rider + packaging cost by hour of day (IST)"
          csvFilename="hourly_costs.csv"
          csvRows={hourly_costs}
        >
          <div className="h-[240px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hourly_costs} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2B45" vertical={false} />
                <XAxis dataKey="hour_ist" stroke="#94A3B8" fontSize={10} />
                <YAxis stroke="#94A3B8" fontSize={10} tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 0 })} />} />
                <Bar dataKey="total_variable_cost" name="Total Var Cost" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <div className="panel p-5 space-y-4">
          <h3 className="text-sm sm:text-base font-semibold text-[#F8FAFC]">
            Refund Sensitivity & Formula Guide
          </h3>
          <DataTable
            caption="Refund-adjusted CM sensitivity"
            rows={refund_sensitivity}
            columns={[
              { key: 'scenario', label: 'Scenario', isRowHeader: true },
              { key: 'total_cm', label: 'Total CM', align: 'right', render: (v) => formatINR(v, { decimals: 0 }) },
              { key: 'cm_per_order', label: 'CM / Order', align: 'right', render: (v) => formatINR(v, { decimals: 2 }) },
            ]}
          />
          <div className="text-xs text-[#94A3B8] space-y-1.5 border-t border-[#22304D] pt-3">
            <p><strong className="text-[#CBD5E1]">Net Revenue:</strong> {formula_notes.net_revenue}</p>
            <p><strong className="text-[#CBD5E1]">Variable Costs:</strong> {formula_notes.variable_costs}</p>
            <p><strong className="text-[#CBD5E1]">Fixed Store Cost:</strong> {formula_notes.fixed_store_cost}</p>
            <p className="text-[#F59E0B]/90">{formula_notes.disclaimer}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
