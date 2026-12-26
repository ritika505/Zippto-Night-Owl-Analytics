import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { DarkChartTooltip, EmptyState, ErrorBanner, LoadingSkeleton } from '../components/StateWidgets';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { useFilters } from '../context/FilterContext';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber, formatPct } from '../utils/formatters';

export default function BusinessPerformancePage() {
  const { filters } = useFilters();
  const { colors } = useDashboardCustomization();
  const { data, loading, error, refetch } = useApiData(
    () => api.getBusinessPerformance(filters),
    [JSON.stringify(filters)]
  );

  if (loading) return <LoadingSkeleton cards={3} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;
  if (!data || data.daily_orders.length === 0) return <EmptyState />;

  const { daily_orders, by_city, by_band, hourly, promos } = data;

  return (
    <div className="space-y-6">
      {/* Daily orders trend */}
      <ChartCard
        title="Orders Over Time (Daily IST)"
        subtitle="Night vs Day delivered order volume"
        csvFilename="daily_orders.csv"
        csvRows={daily_orders}
      >
        <div className="h-[300px]">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={daily_orders} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="dayGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={colors.dayColor} stopOpacity={0.28} />
                  <stop offset="95%" stopColor={colors.dayColor} stopOpacity={0} />
                </linearGradient>
                <linearGradient id="nightGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={colors.nightColor} stopOpacity={0.35} />
                  <stop offset="95%" stopColor={colors.nightColor} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} />
              <XAxis dataKey="date" stroke={colors.axisColor} fontSize={10} tickFormatter={(d) => String(d).slice(5)} />
              <YAxis stroke={colors.axisColor} fontSize={11} />
              <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Area type="monotone" dataKey="day_orders" name="Day Orders" stroke={colors.dayColor} fill="url(#dayGrad)" strokeWidth={2} />
              <Area type="monotone" dataKey="night_orders" name="Night Orders" stroke={colors.nightColor} fill="url(#nightGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      {/* City breakdown row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Net GMV & Night Share by City"
          subtitle="Ranked by total Net GMV (GMV minus refunds)"
          csvFilename="performance_by_city.csv"
          csvRows={by_city}
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={by_city} margin={{ top: 8, right: 16, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="city" stroke={colors.axisColor} fontSize={11} />
                <YAxis yAxisId="left" stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${(v / 1e7).toFixed(1)}Cr`} />
                <YAxis yAxisId="right" orientation="right" stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  content={
                    <DarkChartTooltip
                      valueFormatter={(v, name) =>
                        name.includes('Share') ? formatPct(v, 2) : formatINR(v, { decimals: 0 })
                      }
                    />
                  }
                />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="net_gmv" name="Net GMV" fill={colors.barColor} radius={[6, 6, 0, 0]} />
                <Line yAxisId="right" type="monotone" dataKey="night_share_pct" name="Night Share %" stroke={colors.lineColor} strokeWidth={2.5} dot={{ r: 4 }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Night vs Day SLA & Refund Rate"
          subtitle="On-time delivery % and refunded GMV % (parent-order attributed)"
          csvFilename="performance_by_band.csv"
          csvRows={by_band}
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={by_band} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2B45" vertical={false} />
                <XAxis dataKey="time_band" stroke="#94A3B8" fontSize={12} />
                <YAxis yAxisId="left" stroke="#94A3B8" fontSize={11} tickFormatter={(v) => `${v}%`} />
                <YAxis yAxisId="right" orientation="right" stroke="#94A3B8" fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatPct(v, 2)} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="on_time_pct" name="On-Time SLA %" fill={colors.positiveColor} radius={[6, 6, 0, 0]} />
                <Bar yAxisId="right" dataKey="refund_rate_pct" name="Refund Rate %" fill={colors.negativeColor} radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Hourly SLA + Volume */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Hourly Order Distribution (IST)"
          subtitle="Hours 04:00–05:59 have zero orders (store maintenance window)"
          csvFilename="hourly_performance.csv"
          csvRows={hourly}
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hourly} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2B45" vertical={false} />
                <XAxis dataKey="hour_ist" stroke="#94A3B8" fontSize={10} />
                <YAxis stroke="#94A3B8" fontSize={11} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                <Bar dataKey="orders" name="Orders" radius={[4, 4, 0, 0]}>
                  {hourly.map((h, i) => (
                    <Cell key={i} fill={h.time_band === 'Night' ? colors.nightColor : colors.dayColor} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Hourly On-Time % & Refund Rate"
          subtitle="Operational quality across the 24-hour clock"
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={hourly} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2B45" />
                <XAxis dataKey="hour_ist" stroke="#94A3B8" fontSize={10} />
                <YAxis yAxisId="left" stroke="#94A3B8" fontSize={11} domain={[40, 100]} tickFormatter={(v) => `${v}%`} />
                <YAxis yAxisId="right" orientation="right" stroke="#94A3B8" fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatPct(v, 2)} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line yAxisId="left" type="monotone" dataKey="on_time_pct" name="On-Time %" stroke={colors.positiveColor} strokeWidth={2} dot={{ r: 2.5 }} />
                <Line yAxisId="right" type="monotone" dataKey="refund_rate_pct" name="Refund Rate %" stroke={colors.negativeColor} strokeWidth={2} dot={{ r: 2.5 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* City table + Promo table */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard title="City Performance Summary" csvFilename="city_perf_table.csv" csvRows={by_city}>
          <DataTable
            caption="City performance metrics"
            rows={by_city}
            columns={[
              { key: 'city', label: 'City', isRowHeader: true },
              { key: 'total_orders', label: 'Orders', align: 'right', render: (v) => formatNumber(v) },
              { key: 'night_share_pct', label: 'Night %', align: 'right', render: (v) => formatPct(v, 1) },
              { key: 'night_aov', label: 'Night AOV', align: 'right', render: (v) => formatINR(v, { decimals: 0 }) },
              { key: 'day_aov', label: 'Day AOV', align: 'right', render: (v) => formatINR(v, { decimals: 0 }) },
              { key: 'on_time_pct', label: 'SLA %', align: 'right', render: (v) => formatPct(v, 1) },
              { key: 'refund_rate_pct', label: 'Refund %', align: 'right', render: (v) => formatPct(v, 2) },
            ]}
          />
        </ChartCard>

        <ChartCard title="Promo Code Breakdown" csvFilename="promo_breakdown.csv" csvRows={promos}>
          <DataTable
            caption="Promo code performance"
            rows={promos}
            columns={[
              { key: 'time_band', label: 'Band', isRowHeader: true },
              { key: 'promo_code', label: 'Promo' },
              { key: 'orders', label: 'Orders', align: 'right', render: (v) => formatNumber(v) },
              { key: 'avg_gmv', label: 'Avg GMV', align: 'right', render: (v) => formatINR(v, { decimals: 0 }) },
              { key: 'avg_discount', label: 'Avg Disc', align: 'right', render: (v) => formatINR(v, { decimals: 2 }) },
              { key: 'on_time_pct', label: 'SLA %', align: 'right', render: (v) => formatPct(v, 1) },
            ]}
          />
        </ChartCard>
      </div>
    </div>
  );
}
