import {
  AlertTriangle,
  CheckCircle2,
  CircleDollarSign,
  Clock,
  Info,
  Moon,
  PackageCheck,
  Repeat,
  ShoppingBag,
  Wallet,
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
import CustomizableGrid from '../components/CustomizableGrid';
import KpiCard from '../components/KpiCard';
import { Badge, DarkChartTooltip, EmptyState, ErrorBanner, LoadingSkeleton } from '../components/StateWidgets';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { useFilters } from '../context/FilterContext';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber, formatPct } from '../utils/formatters';

export default function OverviewPage() {
  const { filters } = useFilters();
  const { colors, widgetSizes } = useDashboardCustomization();
  const { data, loading, error, refetch } = useApiData(
    () => api.getOverview(filters),
    [JSON.stringify(filters)]
  );

  if (loading) return <LoadingSkeleton cards={6} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;
  if (!data || data.kpis.total_delivered_orders === 0) {
    return <EmptyState title="No orders match these filters" message="Reset filters to explore all 4 cities and post-launch weeks." />;
  }

  const { kpis, weekly_trend, net_gmv_by_city, cm_by_city, aov_comparison, hourly_distribution, insights } = data;

  const toneIcon = {
    success: <CheckCircle2 className="w-4 h-4 text-[#22C55E] shrink-0 mt-0.5" />,
    warning: <AlertTriangle className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />,
    danger: <AlertTriangle className="w-4 h-4 text-[#EF4444] shrink-0 mt-0.5" />,
    info: <Info className="w-4 h-4 text-[#38BDF8] shrink-0 mt-0.5" />,
  };

  return (
    <div className="space-y-6">
      {/* Scope header strip */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge tone="accent">{data.scope_label}</Badge>
          <Badge tone="info">{filters.city === 'All' ? 'All 4 Cities' : filters.city}</Badge>
          {filters.experiment_group !== 'All' && (
            <Badge tone="warning">Arm: {filters.experiment_group}</Badge>
          )}
        </div>
        <p className="text-[11px] text-[#94A3B8]">
          Store cost mode: <span className="text-[#CBD5E1] font-medium">{kpis.store_cost_mode}</span>
        </p>
      </div>

      {/* 7 Headline KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        <KpiCard
          index={0}
          label="Total Delivered Orders"
          value={formatNumber(kpis.total_delivered_orders)}
          icon={PackageCheck}
          accent="violet"
          deltaPct={kpis.day_orders_vs_prelaunch_pct}
          deltaLabel={
            kpis.day_orders_vs_prelaunch_pct !== null
              ? 'Day orders vs pre-launch'
              : `${formatNumber(kpis.night_orders)} night orders`
          }
        />
        <KpiCard
          index={1}
          label="Net GMV"
          value={formatINR(kpis.net_gmv, { compact: true })}
          icon={Wallet}
          accent="sky"
          subtext={`Refund rate: ${formatPct(kpis.refund_rate_pct)}`}
        />
        <KpiCard
          index={2}
          label="Night Order Share"
          value={formatPct(kpis.night_order_share_pct, 2)}
          icon={Moon}
          accent="violet"
          subtext={`${formatNumber(kpis.night_orders)} of ${formatNumber(kpis.total_delivered_orders)} orders`}
        />
        <KpiCard
          index={3}
          label="Night AOV"
          value={formatINR(kpis.night_aov, { decimals: 2 })}
          icon={ShoppingBag}
          accent="amber"
          subtext={kpis.day_aov ? `Day AOV: ${formatINR(kpis.day_aov, { decimals: 2 })}` : 'Night orders only'}
        />
        <KpiCard
          index={4}
          label="Night CM / Order"
          value={formatINR(kpis.night_cm_per_order, { decimals: 2 })}
          icon={CircleDollarSign}
          accent={kpis.night_cm_per_order < 0 ? 'red' : 'green'}
          subtext={`Total: ${formatINR(kpis.night_cm_total, { compact: true })} (incl. store fixed)`}
        />
        <KpiCard
          index={5}
          label="Night Repeat Rate"
          value={formatPct(kpis.night_repeat_rate_pct, 2)}
          icon={Repeat}
          accent="green"
          subtext={`${formatNumber(kpis.repeat_night_customers)} of ${formatNumber(kpis.night_customers)} night buyers`}
        />
        <KpiCard
          index={6}
          label="On-Time Delivery %"
          value={formatPct(kpis.on_time_pct, 2)}
          icon={Clock}
          accent="sky"
          subtext={`Refund rate: ${formatPct(kpis.refund_rate_pct)}`}
        />
      </div>

      {/* Customizable Charts & Insights Grid */}
      <CustomizableGrid
        items={[
          {
            id: 'overview_trend',
            render: () => (
              <ChartCard
                widgetId="overview_trend"
                title="Night vs Day Order Trend"
                subtitle="Weekly delivered orders across Weeks 1–16 (Night launched Week 9)"
                csvFilename="weekly_order_trend.csv"
                csvRows={weekly_trend}
              >
                <div style={{ height: widgetSizes.overview_trend?.height || 290 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={weekly_trend} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} />
                      <XAxis dataKey="week_num" stroke={colors.axisColor} fontSize={11} tickFormatter={(w) => `W${w}`} />
                      <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`} />
                      <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                      <Legend wrapperStyle={{ fontSize: 12, color: colors.axisColor }} />
                      <ReferenceLine x={9} stroke={colors.nightColor} strokeDasharray="4 4" label={{ value: 'Launch', fill: colors.nightColor, fontSize: 10, position: 'insideTopRight' }} />
                      <Line type="monotone" dataKey="day_orders" name="Day Orders" stroke={colors.dayColor} strokeWidth={2.4} dot={{ r: 3 }} activeDot={{ r: 5 }} />
                      <Line type="monotone" dataKey="night_orders" name="Night Orders" stroke={colors.nightColor} strokeWidth={2.4} dot={{ r: 3 }} activeDot={{ r: 5 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            ),
          },
          {
            id: 'overview_net_gmv_city',
            render: () => (
              <ChartCard
                widgetId="overview_net_gmv_city"
                title="Net GMV by City"
                subtitle="Gross GMV minus parent-order-attributed refunds"
                csvFilename="net_gmv_by_city.csv"
                csvRows={net_gmv_by_city}
              >
                <div style={{ height: widgetSizes.overview_net_gmv_city?.height || 290 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={net_gmv_by_city} margin={{ top: 8, right: 16, left: 6, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                      <XAxis dataKey="city" stroke={colors.axisColor} fontSize={11} />
                      <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${(v / 1e7).toFixed(1)}Cr`} />
                      <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 0 })} />} />
                      <Bar dataKey="net_gmv" name="Net GMV" fill={colors.barColor} radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            ),
          },
          {
            id: 'overview_cm_city',
            render: () => (
              <ChartCard
                widgetId="overview_cm_city"
                title="Contribution Margin by City"
                subtitle="Night CM per order (incl. fixed store cost)"
                csvFilename="cm_by_city.csv"
                csvRows={cm_by_city}
              >
                <div style={{ height: widgetSizes.overview_cm_city?.height || 260 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={cm_by_city} layout="vertical" margin={{ top: 4, right: 20, left: 10, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} horizontal={false} />
                      <XAxis type="number" stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                      <YAxis type="category" dataKey="city" stroke={colors.axisColor} fontSize={11} width={78} />
                      <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 2 })} />} />
                      <ReferenceLine x={0} stroke={colors.axisColor} />
                      <Bar dataKey="night_cm_per_order" name="CM / Night Order" radius={[0, 5, 5, 0]}>
                        {cm_by_city.map((entry, idx) => (
                          <Cell
                            key={idx}
                            fill={entry.night_cm_per_order >= 0 ? colors.positiveColor : colors.negativeColor}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            ),
          },
          {
            id: 'overview_aov_comparison',
            render: () => (
              <ChartCard
                widgetId="overview_aov_comparison"
                title="Night vs Day AOV"
                subtitle="Average gross basket value (₹)"
              >
                <div style={{ height: widgetSizes.overview_aov_comparison?.height || 260 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={aov_comparison} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                      <XAxis dataKey="band" stroke={colors.axisColor} fontSize={12} />
                      <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                      <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 2 })} />} />
                      <Bar dataKey="aov" name="AOV (GMV)" radius={[8, 8, 0, 0]} barSize={58}>
                        <Cell fill={colors.nightColor} />
                        <Cell fill={colors.dayColor} />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            ),
          },
          {
            id: 'overview_hourly',
            render: () => (
              <ChartCard
                widgetId="overview_hourly"
                title="Orders by Hour (IST)"
                subtitle="Night (00–03) vs Day (06–23)"
                csvFilename="hourly_distribution.csv"
                csvRows={hourly_distribution}
              >
                <div style={{ height: widgetSizes.overview_hourly?.height || 260 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hourly_distribution} margin={{ top: 8, right: 8, left: -10, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                      <XAxis dataKey="hour_ist" stroke={colors.axisColor} fontSize={10} />
                      <YAxis stroke={colors.axisColor} fontSize={10} tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`} />
                      <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                      <Bar dataKey="orders" name="Orders" radius={[3, 3, 0, 0]}>
                        {hourly_distribution.map((row, idx) => (
                          <Cell key={idx} fill={row.time_band === 'Night' ? colors.nightColor : colors.dayColor} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            ),
          },
          ...(insights && insights.length > 0
            ? [
                {
                  id: 'overview_insights',
                  render: () => (
                    <ChartCard
                      widgetId="overview_insights"
                      title="Key Business Insights"
                      subtitle="Grounded executive takeaways from current filter scope"
                    >
                      <div className="space-y-3">
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                          {insights.map((ins, i) => (
                            <div
                              key={i}
                              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-inset)] p-3.5 flex items-start gap-2.5"
                            >
                              {toneIcon[ins.tone] || toneIcon.info}
                              <div>
                                <p className="text-xs font-semibold text-[var(--text-main)]">{ins.title}</p>
                                <p className="text-xs text-[var(--text-muted)] mt-1 leading-relaxed">{ins.text}</p>
                              </div>
                            </div>
                          ))}
                        </div>
                        <p className="text-[11px] text-[var(--text-muted)] pt-1">
                          Scope note: Contribution Margin excludes corporate overhead, marketing/CAC, technology, and daytime fixed leases/staff. It is not company net profit.
                        </p>
                      </div>
                    </ChartCard>
                  ),
                },
              ]
            : []),
        ]}
      />
    </div>
  );
}
