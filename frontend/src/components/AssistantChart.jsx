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
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { DarkChartTooltip } from './StateWidgets';
import { formatNumber } from '../utils/formatters';

/** Inline Recharts renderer for structured Zippto AI Assistant responses. */
export default function AssistantChart({ chart }) {
  const { colors } = useDashboardCustomization();
  if (!chart || !Array.isArray(chart.data) || chart.data.length === 0) return null;

  const { type = 'bar', title, xKey = 'name', series = [], data } = chart;
  const primarySeries = series[0] || { key: 'value', name: 'Value', color: '#8B5CF6' };
  const hasNegative = data.some((d) => Number(d[primarySeries.key]) < 0);

  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3.5 space-y-2.5">
      {title && (
        <p className="text-xs font-semibold text-[var(--text-main)]">{title}</p>
      )}
      <div className="h-[220px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          {type === 'line' ? (
            <LineChart data={data} margin={{ top: 6, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} />
              <XAxis dataKey={xKey} stroke={colors.axisColor} fontSize={10} />
              <YAxis stroke={colors.axisColor} fontSize={10} />
              <Tooltip
                content={
                  <DarkChartTooltip
                    valueFormatter={(v) =>
                      typeof v === 'number' ? formatNumber(v, Number.isInteger(v) ? 0 : 2) : v
                    }
                  />
                }
              />
              {series.length > 1 && <Legend wrapperStyle={{ fontSize: 11 }} />}
              {series.map((s) => (
                <Line
                  key={s.key}
                  type="monotone"
                  dataKey={s.key}
                  name={s.name}
                  stroke={s.color || '#8B5CF6'}
                  strokeWidth={2.2}
                  dot={data.length <= 20 ? { r: 2.5 } : false}
                  connectNulls={false}
                />
              ))}
            </LineChart>
          ) : (
            <BarChart data={data} margin={{ top: 6, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.gridColor} vertical={false} />
              <XAxis dataKey={xKey} stroke={colors.axisColor} fontSize={10} />
              <YAxis stroke={colors.axisColor} fontSize={10} />
              {hasNegative && <ReferenceLine y={0} stroke={colors.axisColor} />}
              <Tooltip
                content={
                  <DarkChartTooltip
                    valueFormatter={(v) =>
                      typeof v === 'number' ? formatNumber(v, Number.isInteger(v) ? 0 : 2) : v
                    }
                  />
                }
              />
              {series.length > 1 && <Legend wrapperStyle={{ fontSize: 11 }} />}
              {series.map((s) => (
                <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color || '#8B5CF6'} radius={[5, 5, 0, 0]}>
                  {series.length === 1 &&
                    data.map((row, idx) => {
                      const v = Number(row[s.key]);
                      const fill =
                        hasNegative && !Number.isNaN(v)
                          ? v >= 0
                            ? colors.positiveColor
                            : colors.negativeColor
                          : s.color || colors.barColor;
                      return <Cell key={idx} fill={fill} />;
                    })}
                </Bar>
              ))}
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}
