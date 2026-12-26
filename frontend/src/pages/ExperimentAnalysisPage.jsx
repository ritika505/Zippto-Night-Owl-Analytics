import { CheckCircle2, FlaskConical, ShieldCheck, XCircle } from 'lucide-react';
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
import { Badge, DarkChartTooltip, ErrorBanner, LoadingSkeleton } from '../components/StateWidgets';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { useFilters } from '../context/FilterContext';
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber, formatPValue, formatPct } from '../utils/formatters';

export default function ExperimentAnalysisPage() {
  const { filters } = useFilters();
  const { colors } = useDashboardCustomization();
  const { data, loading, error, refetch } = useApiData(
    () => api.getExperiment({ city: filters.city }),
    [filters.city]
  );

  if (loading) return <LoadingSkeleton cards={4} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;

  const { verdict, srm, assigned_users, metrics, proportions, aov_check, weekly_lift, balance, city_heterogeneity } = data;
  const ordM = metrics.find((m) => m.column === 'post_night_orders');
  const cmM = metrics.find((m) => m.column === 'post_night_cm_before_store');
  const gmvM = metrics.find((m) => m.column === 'post_night_net_gmv');

  const verdictStyle =
    verdict.tone === 'success'
      ? 'border-[#22C55E]/40 bg-[#22C55E]/10'
      : verdict.tone === 'danger'
      ? 'border-[#EF4444]/40 bg-[#EF4444]/10'
      : 'border-[#F59E0B]/40 bg-[#F59E0B]/10';

  return (
    <div className="space-y-6">
      {/* Dynamic statistically computed verdict */}
      <section className={`panel p-5 border ${verdictStyle} flex flex-col sm:flex-row sm:items-center justify-between gap-4`}>
        <div className="flex items-start gap-3">
          {verdict.tone === 'danger' ? (
            <XCircle className="w-6 h-6 text-[#EF4444] shrink-0 mt-0.5" />
          ) : (
            <CheckCircle2 className="w-6 h-6 text-[#22C55E] shrink-0 mt-0.5" />
          )}
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-[#94A3B8] font-semibold">
                Experiment Verdict (Computed Dynamically)
              </span>
              <Badge tone={verdict.tone}>{verdict.label}</Badge>
            </div>
            <p className="text-sm text-[#F8FAFC] mt-1 leading-relaxed">{verdict.summary}</p>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0 text-xs text-[#CBD5E1] bg-[#0B1020]/60 px-3 py-2 rounded-lg border border-[#22304D]">
          <ShieldCheck className="w-4 h-4 text-[#22C55E]" />
          SRM: {srm.srm_detected_alpha_001 ? 'FLAG' : 'PASS'} (p={formatPValue(srm.p_value)})
        </div>
      </section>

      {/* ITT KPI strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          index={0}
          label="Assigned Users (ITT)"
          value={formatNumber(assigned_users.total)}
          icon={FlaskConical}
          accent="violet"
          subtext={`Free: ${formatNumber(assigned_users.free_delivery)} · Ctrl: ${formatNumber(assigned_users.control)}`}
        />
        <KpiCard
          index={1}
          label="Night Orders / User"
          value={ordM.free_delivery.toFixed(4)}
          deltaPct={ordM.lift_pct}
          deltaLabel={`vs ${ordM.control.toFixed(4)} control`}
          accent="green"
        />
        <KpiCard
          index={2}
          label="Net GMV / Assigned User"
          value={formatINR(gmvM.free_delivery, { decimals: 2 })}
          deltaPct={gmvM.lift_pct}
          deltaLabel={`vs ${formatINR(gmvM.control, { decimals: 2 })}`}
          accent="sky"
        />
        <KpiCard
          index={3}
          label="Variable CM / User (ITT)"
          value={formatINR(cmM.free_delivery, { decimals: 2 })}
          deltaPct={cmM.lift_pct}
          deltaLabel={`vs ${formatINR(cmM.control, { decimals: 2 })} (p=${formatPValue(cmM.p_value)})`}
          accent={cmM.diff < 0 ? 'red' : 'green'}
        />
      </div>

      {/* ITT Metrics Table */}
      <ChartCard
        title="Intention-to-Treat (ITT) Metrics & Statistical Tests"
        subtitle="All assigned users retained in denominator (incl. non-orderers). 95% Welch CIs, Mann-Whitney U p-values & power."
        csvFilename="experiment_itt_metrics.csv"
        csvRows={metrics}
      >
        <DataTable
          caption="Experiment ITT statistical results"
          rows={metrics}
          columns={[
            { key: 'metric', label: 'Metric', isRowHeader: true },
            {
              key: 'causal_status',
              label: 'Type',
              render: (v) => <Badge tone={v === 'Causal' ? 'accent' : 'info'}>{v}</Badge>,
            },
            { key: 'free_delivery', label: 'Free Del.', align: 'right', render: (v) => Number(v).toFixed(4) },
            { key: 'control', label: 'Control', align: 'right', render: (v) => Number(v).toFixed(4) },
            { key: 'diff', label: 'Diff', align: 'right', render: (v) => (v > 0 ? `+${Number(v).toFixed(4)}` : Number(v).toFixed(4)) },
            {
              key: 'lift_pct',
              label: 'Lift %',
              align: 'right',
              render: (v) => (
                <span className={v >= 0 ? 'text-[#22C55E] font-medium' : 'text-[#EF4444] font-medium'}>
                  {formatPct(v, 2, true)}
                </span>
              ),
            },
            {
              key: 'ci_low',
              label: '95% CI',
              align: 'right',
              render: (_, r) => `[${Number(r.ci_low).toFixed(3)}, ${Number(r.ci_high).toFixed(3)}]`,
            },
            { key: 'p_value', label: 'Welch p', align: 'right', render: (v) => formatPValue(v) },
            { key: 'power', label: 'Power', align: 'right', render: (v) => formatPct(v * 100, 1) },
            {
              key: 'significant',
              label: 'Sig.',
              align: 'center',
              render: (v) => <Badge tone={v ? 'success' : 'neutral'}>{v ? 'Yes' : 'No'}</Badge>,
            },
          ]}
        />
      </ChartCard>

      {/* Weekly Lift + City Heterogeneity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Weekly Night Orders Lift (% vs Control)"
          subtitle="Stability of free-delivery lift across Weeks 9–16"
          csvFilename="experiment_weekly_lift.csv"
          csvRows={weekly_lift}
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={weekly_lift} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} />
                <XAxis dataKey="week_num" stroke={colors.axisColor} fontSize={11} tickFormatter={(w) => `W${w}`} />
                <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `${v}%`} />
                <ReferenceLine y={0} stroke={colors.negativeColor} strokeDasharray="4 4" />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatPct(v, 2, true)} />} />
                <Line type="monotone" dataKey="lift_pct" name="Order Lift %" stroke={colors.positiveColor} strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="City Subgroup: Variable CM Impact (₹ / User)"
          subtitle="Margin erosion occurs in every single city (FDR-adjusted)"
          csvFilename="experiment_city_heterogeneity.csv"
          csvRows={city_heterogeneity}
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={city_heterogeneity} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
                <XAxis dataKey="city" stroke={colors.axisColor} fontSize={11} />
                <YAxis stroke={colors.axisColor} fontSize={11} tickFormatter={(v) => `₹${v}`} />
                <ReferenceLine y={0} stroke={colors.axisColor} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 2 })} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="var_cm_diff_per_user" name="Var CM Diff / User (₹)" radius={[5, 5, 0, 0]}>
                  {city_heterogeneity.map((c, idx) => (
                    <Cell key={idx} fill={c.var_cm_diff_per_user >= 0 ? colors.positiveColor : colors.negativeColor} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      {/* Proportions + Balance + AOV note */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <ChartCard title="Conversion & Repeat Rates" subtitle={`Conditional Night AOV: Free ${formatINR(aov_check.free_delivery, { decimals: 2 })} vs Ctrl ${formatINR(aov_check.control, { decimals: 2 })} (p=${formatPValue(aov_check.p_value)})`}>
          <DataTable
            caption="Experiment binary proportions"
            rows={proportions}
            columns={[
              { key: 'metric', label: 'Metric', isRowHeader: true },
              { key: 'causal_status', label: 'Type', render: (v) => <Badge tone={v === 'Causal' ? 'accent' : 'warning'}>{v}</Badge> },
              { key: 'free_delivery_pct', label: 'Free %', align: 'right', render: (v) => formatPct(v, 2) },
              { key: 'control_pct', label: 'Ctrl %', align: 'right', render: (v) => formatPct(v, 2) },
              { key: 'diff_pp', label: 'Diff (pp)', align: 'right', render: (v) => (v > 0 ? `+${v.toFixed(2)}` : v.toFixed(2)) },
              { key: 'p_value', label: 'p-value', align: 'right', render: (v) => formatPValue(v) },
            ]}
          />
        </ChartCard>

        <ChartCard title="Pre-Launch Balance Checks (Weeks 1–8)" subtitle="Validates randomization quality prior to treatment">
          <DataTable
            caption="Pre-launch covariate balance"
            rows={balance}
            columns={[
              { key: 'covariate', label: 'Covariate', isRowHeader: true },
              { key: 'free_delivery_mean', label: 'Free Mean', align: 'right', render: (v) => Number(v).toFixed(2) },
              { key: 'control_mean', label: 'Ctrl Mean', align: 'right', render: (v) => Number(v).toFixed(2) },
              { key: 'p_value', label: 'p-value', align: 'right', render: (v) => formatPValue(v) },
              { key: 'balanced_alpha_005', label: 'Balanced', align: 'center', render: (v) => <Badge tone={v ? 'success' : 'warning'}>{v ? 'Yes' : 'Check'}</Badge> },
            ]}
          />
        </ChartCard>
      </div>
    </div>
  );
}
