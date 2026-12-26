import { Moon, Repeat, Sun, UserCheck, Users } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import KpiCard from '../components/KpiCard';
import { DarkChartTooltip, ErrorBanner, LoadingSkeleton } from '../components/StateWidgets';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { useFilters } from '../context/FilterContext';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber, formatPct } from '../utils/formatters';

const PIE_COLORS = ['#38BDF8', '#8B5CF6'];
const OVERLAP_COLORS = ['#8B5CF6', '#38BDF8', '#22C55E', '#334155'];

export default function CustomerInsightsPage() {
  const { filters } = useFilters();
  const { colors } = useDashboardCustomization();
  const pieColors = colors.piePalette || PIE_COLORS;
  const { data, loading, error, refetch } = useApiData(
    () => api.getCustomerInsights(filters),
    [filters.city, filters.experiment_group]
  );

  if (loading) return <LoadingSkeleton cards={4} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;

  const { summary, new_vs_repeat, channel_overlap, frequency_histogram, tenure_segments, buyer_segments, daytime_comparison } = data;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          index={0}
          label="Total Customers"
          value={formatNumber(summary.total_customers)}
          icon={Users}
          accent="sky"
          subtext={`${formatNumber(summary.night_buyers)} active night buyers`}
        />
        <KpiCard
          index={1}
          label="Night Repeat Rate"
          value={formatPct(summary.repeat_rate_pct, 2)}
          icon={Repeat}
          accent="green"
          subtext={`${formatNumber(summary.repeat_night_buyers)} placed 2+ night orders`}
        />
        <KpiCard
          index={2}
          label="Night + Day Overlap"
          value={formatPct(summary.night_who_also_order_day_pct, 1)}
          icon={Sun}
          accent="violet"
          subtext={`${formatNumber(summary.night_who_also_order_day)} night buyers also order daytime`}
        />
        <KpiCard
          index={3}
          label="Avg Night Orders / Buyer"
          value={summary.avg_orders_per_night_buyer.toFixed(2)}
          icon={Moon}
          accent="amber"
          subtext="Post-launch Weeks 9–16"
        />
      </div>

      {/* Pie + Channel Overlap */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="One-Time vs Repeat Night Buyers"
          subtitle="Share of active night customers placing ≥2 orders since launch"
          csvFilename="new_vs_repeat_night.csv"
          csvRows={new_vs_repeat}
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={new_vs_repeat}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={62}
                  outerRadius={95}
                  paddingAngle={4}
                  label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(1)}%`}
                >
                  {new_vs_repeat.map((_, i) => (
                    <Cell key={i} fill={pieColors[i % pieColors.length]} />
                  ))}
                </Pie>
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Day vs Night Customer Overlap"
          subtitle="Distribution of all assigned customers across ordering bands"
          csvFilename="channel_overlap.csv"
          csvRows={channel_overlap}
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={channel_overlap} layout="vertical" margin={{ top: 8, right: 20, left: 20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} horizontal={false} />
                <XAxis type="number" stroke={colors.axisColor} fontSize={11} />
                <YAxis type="category" dataKey="segment" stroke={colors.axisColor} fontSize={11} width={130} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                <Bar dataKey="customers" name="Customers" radius={[0, 6, 6, 0]}>
                  {channel_overlap.map((_, i) => (
                    <Cell key={i} fill={pieColors[i % pieColors.length] || OVERLAP_COLORS[i % OVERLAP_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Frequency histogram + Tenure */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Night Ordering Frequency Distribution"
          subtitle="Number of night orders placed per active night buyer"
          csvFilename="night_frequency_histogram.csv"
          csvRows={frequency_histogram}
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={frequency_histogram} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="bucket" stroke={colors.axisColor} fontSize={11} label={{ value: 'Orders', position: 'insideBottom', offset: -2, fill: colors.axisColor, fontSize: 10 }} />
                <YAxis stroke={colors.axisColor} fontSize={11} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatNumber(v)} />} />
                <Bar dataKey="customers" name="Customers" fill={colors.nightColor} radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Night Activation by Account Tenure"
          subtitle="% of users placing at least one night order by signup tenure"
          csvFilename="tenure_segments.csv"
          csvRows={tenure_segments}
        >
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tenure_segments} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="tenure_bucket" stroke={colors.axisColor} fontSize={11} />
                <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatPct(v, 2)} />} />
                <Bar dataKey="night_activation_pct" name="Night Activation %" fill={colors.barColor} radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Bonus 1: Daytime Behavior of Night Customers */}
      {daytime_comparison && daytime_comparison.length > 0 && (
        <ChartCard
          title="Bonus Analysis: Daytime Behavior of Night Customers"
          subtitle="Observational comparison — night buyers vs non-night users (selection bias applies: heavy users order more in both bands)"
          csvFilename="daytime_behavior_comparison.csv"
          csvRows={daytime_comparison}
        >
          <DataTable
            caption="Daytime ordering behavior comparison"
            rows={daytime_comparison}
            columns={[
              { key: 'cohort', label: 'Customer Cohort', isRowHeader: true },
              { key: 'customers', label: 'Customers', align: 'right', render: (v) => formatNumber(v) },
              { key: 'avg_day_orders', label: 'Avg Day Orders', align: 'right', render: (v) => Number(v).toFixed(3) },
              { key: 'avg_day_gmv', label: 'Avg Day GMV', align: 'right', render: (v) => formatINR(v, { decimals: 2 }) },
              { key: 'day_active_pct', label: 'Day Active %', align: 'right', render: (v) => formatPct(v, 1) },
            ]}
          />
        </ChartCard>
      )}

      {/* Buyer Segments Table */}
      <ChartCard
        title="Night Customer Segmentation"
        subtitle="Comparing order volume, basket size, and daytime engagement"
        csvFilename="buyer_segments.csv"
        csvRows={buyer_segments}
        headerRight={<UserCheck className="w-4 h-4 text-[#8B5CF6]" />}
      >
        <DataTable
          caption="Customer frequency segments"
          rows={buyer_segments}
          columns={[
            { key: 'segment', label: 'Segment', isRowHeader: true },
            { key: 'customers', label: 'Customers', align: 'right', render: (v) => formatNumber(v) },
            { key: 'night_orders', label: 'Night Orders', align: 'right', render: (v) => formatNumber(v) },
            { key: 'avg_night_aov', label: 'Night AOV', align: 'right', render: (v) => formatINR(v, { decimals: 2 }) },
            { key: 'avg_day_orders', label: 'Avg Day Ord', align: 'right', render: (v) => Number(v).toFixed(2) },
            { key: 'total_night_gmv', label: 'Total Night GMV', align: 'right', render: (v) => formatINR(v, { compact: true }) },
          ]}
        />
      </ChartCard>
    </div>
  );
}
