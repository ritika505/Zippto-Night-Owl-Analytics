import { Activity, Calendar, Sparkles, TrendingUp } from 'lucide-react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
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
import { useApiData } from '../hooks/useApiData';
import { api } from '../services/api';
import { formatINR, formatNumber, formatPct } from '../utils/formatters';

export default function DemandForecastPage() {
  const { colors } = useDashboardCustomization();
  const { data, loading, error, refetch } = useApiData(() => api.getForecast(), []);

  if (loading) return <LoadingSkeleton cards={4} />;
  if (error) return <ErrorBanner message={error} onRetry={refetch} />;

  const { backtest, daily_series, scenarios } = data;
  const winner = backtest[0];
  const actual = daily_series.filter((r) => r.series_type === 'Actual');
  const forecast = daily_series.filter((r) => r.series_type === 'Forecast');
  const projectedOrders = forecast.reduce((acc, r) => acc + (r.orders || 0), 0);
  const statusQuo = scenarios[0];
  const bestScen = [...scenarios].sort((a, b) => b.projected_cm_total_8w - a.projected_cm_total_8w)[0];

  // Unified series explicitly separating actual vs predicted values
  const chartRows = daily_series.map((r) => ({
    date: String(r.date).slice(5),
    fullDate: String(r.date),
    actual_orders: r.series_type === 'Actual' ? r.orders : null,
    forecast_orders: r.series_type === 'Forecast' ? r.orders : null,
    ci_range:
      r.series_type === 'Forecast' && r.ci_low_95 !== null
        ? [r.ci_low_95, r.ci_high_95]
        : null,
  }));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiCard
          index={0}
          label="Winning Model"
          value={winner.model}
          icon={Sparkles}
          accent="violet"
          subtext={`14-day holdout MAPE: ${formatPct(winner.mape_pct, 2)}`}
        />
        <KpiCard
          index={1}
          label="Holdout MAE"
          value={`${winner.mae.toFixed(2)} ord`}
          icon={Activity}
          accent="sky"
          subtext={`RMSE: ${winner.rmse.toFixed(2)} orders/night`}
        />
        <KpiCard
          index={2}
          label="8-Week Forecast Orders"
          value={formatNumber(projectedOrders, 0)}
          icon={Calendar}
          accent="amber"
          subtext={`vs ${formatNumber(actual.reduce((a, r) => a + r.orders, 0))} last 8 wks`}
        />
        <KpiCard
          index={3}
          label="Best Scenario CM (8W)"
          value={formatINR(bestScen.projected_cm_total_8w, { compact: true })}
          icon={TrendingUp}
          accent="green"
          subtext={`vs ${formatINR(statusQuo.projected_cm_total_8w, { compact: true })} status quo`}
        />
      </div>

      {/* Actual vs Forecast */}
      <ChartCard
        title="Historical vs Forecasted Night Orders (Daily IST)"
        subtitle="Solid blue = Actual observed orders · Dashed violet = 8-week forecast with 95% confidence band"
        csvFilename="forecast_daily_night.csv"
        csvRows={daily_series}
      >
        <div className="h-[340px]">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartRows} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} />
              <XAxis dataKey="date" stroke={colors.axisColor} fontSize={10} interval={5} />
              <YAxis stroke={colors.axisColor} fontSize={11} />
              <Tooltip content={<DarkChartTooltip valueFormatter={(v) => (Array.isArray(v) ? `${formatNumber(v[0], 0)} – ${formatNumber(v[1], 0)}` : formatNumber(v, 0))} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Area type="monotone" dataKey="ci_range" name="95% Forecast Band" fill={colors.lineColor} fillOpacity={0.18} stroke="none" />
              <Line type="monotone" dataKey="actual_orders" name="Actual Orders" stroke={colors.dayColor} strokeWidth={2.2} dot={false} connectNulls={false} />
              <Line type="monotone" dataKey="forecast_orders" name="Forecast Orders" stroke={colors.lineColor} strokeWidth={2.4} strokeDasharray="6 4" dot={false} connectNulls={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      {/* Scenarios + Backtest */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <ChartCard
          title="8-Week Strategic Profitability Scenarios"
          subtitle="Projected night CM (₹) under hub consolidation & pricing choices"
          csvFilename="forecast_scenarios_8w.csv"
          csvRows={scenarios}
          className="lg:col-span-2"
        >
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={scenarios} layout="vertical" margin={{ top: 4, right: 24, left: 10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} horizontal={false} />
                <XAxis type="number" stroke={colors.axisColor} fontSize={10} tickFormatter={(v) => `₹${(v / 1e5).toFixed(1)}L`} />
                <YAxis type="category" dataKey="scenario" stroke={colors.axisColor} fontSize={10} width={185} tickFormatter={(s) => s.slice(0, 28)} />
                <ReferenceLine x={0} stroke={colors.axisColor} />
                <Tooltip content={<DarkChartTooltip valueFormatter={(v) => formatINR(v, { decimals: 0 })} />} />
                <Bar dataKey="projected_cm_total_8w" name="Projected 8W CM" radius={[0, 5, 5, 0]}>
                  {scenarios.map((s, idx) => (
                    <Cell key={idx} fill={s.projected_cm_total_8w >= 0 ? colors.positiveColor : colors.negativeColor} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard title="14-Day Out-of-Sample Backtest" subtitle="Ranked by Mean Absolute Error (lower is better)">
          <DataTable
            caption="Forecast model backtest metrics"
            rows={backtest}
            columns={[
              { key: 'model', label: 'Model', isRowHeader: true },
              { key: 'mae', label: 'MAE', align: 'right', render: (v) => v.toFixed(2) },
              { key: 'rmse', label: 'RMSE', align: 'right', render: (v) => v.toFixed(2) },
              { key: 'mape_pct', label: 'MAPE', align: 'right', render: (v) => formatPct(v, 2) },
            ]}
          />
        </ChartCard>
      </div>

      {/* Scenario assumptions table */}
      <ChartCard title="Scenario Modeling Assumptions" subtitle="Transparent breakdown of demand retention, fee, and store count levers">
        <DataTable
          caption="Strategic scenarios comparison"
          rows={scenarios}
          columns={[
            { key: 'scenario', label: 'Scenario', isRowHeader: true },
            { key: 'active_stores', label: 'Stores', align: 'right' },
            { key: 'projected_orders_8w', label: 'Orders (8W)', align: 'right', render: (v) => formatNumber(v, 0) },
            { key: 'fixed_cost_8w', label: 'Fixed Cost', align: 'right', render: (v) => formatINR(v, { compact: true }) },
            {
              key: 'projected_cm_total_8w',
              label: 'Projected CM',
              align: 'right',
              render: (v) => <Badge tone={v >= 0 ? 'success' : 'danger'}>{formatINR(v, { compact: true })}</Badge>,
            },
            { key: 'projected_cm_per_order', label: 'CM / Ord', align: 'right', render: (v) => formatINR(v, { decimals: 2 }) },
            { key: 'key_assumption', label: 'Assumption' },
          ]}
        />
      </ChartCard>
    </div>
  );
}
