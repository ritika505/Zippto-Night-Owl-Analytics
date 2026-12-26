import { useRef } from 'react';
import { Download, GripVertical, Maximize2, Minimize2 } from 'lucide-react';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { exportRowsToCSV } from '../utils/formatters';

/** Standard analytics chart container with CSV export + optional live resize/expand controls. */
export default function ChartCard({
  widgetId,
  title,
  subtitle,
  csvFilename,
  csvRows,
  headerRight,
  children,
  className = '',
}) {
  const {
    editLayoutMode,
    widgetSizes,
    toggleWidgetFullWidth,
    updateWidgetSize,
  } = useDashboardCustomization();

  const dragStartRef = useRef(null);
  const sizeState = widgetId ? widgetSizes[widgetId] : null;
  const isFullWidth = Boolean(sizeState?.fullWidth);

  const handleResizePointerDown = (e) => {
    if (!widgetId) return;
    e.preventDefault();
    e.stopPropagation();
    const startY = e.clientY;
    const startHeight = sizeState?.height || 280;
    dragStartRef.current = { startY, startHeight };

    const onMove = (moveEvt) => {
      if (!dragStartRef.current) return;
      const delta = moveEvt.clientY - dragStartRef.current.startY;
      const nextHeight = Math.max(200, Math.min(520, dragStartRef.current.startHeight + delta));
      updateWidgetSize(widgetId, { preset: 'custom', height: nextHeight });
    };

    const onUp = () => {
      dragStartRef.current = null;
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };

    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  };

  return (
    <section
      className={`panel p-4 sm:p-5 flex flex-col gap-4 relative ${
        editLayoutMode ? 'ring-1 ring-[#8B5CF6]/45' : ''
      } ${className}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2 min-w-0">
          {editLayoutMode && widgetId && (
            <GripVertical
              className="w-4 h-4 text-[#8B5CF6] shrink-0 mt-0.5 cursor-grab"
              aria-hidden="true"
            />
          )}
          <div className="min-w-0">
            <h3 className="text-sm sm:text-base font-semibold text-[var(--text-main)] truncate">
              {title}
            </h3>
            {subtitle && (
              <p className="text-xs text-[var(--text-muted)] mt-0.5 leading-relaxed">
                {subtitle}
              </p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          {headerRight}
          {editLayoutMode && widgetId && (
            <button
              type="button"
              onClick={() => toggleWidgetFullWidth(widgetId)}
              title={isFullWidth ? 'Restore column width' : 'Expand to full width'}
              aria-label={isFullWidth ? `Restore ${title} width` : `Expand ${title} to full width`}
              className="p-1.5 rounded-lg text-[var(--text-muted)] hover:text-[var(--text-main)] bg-[var(--bg-inset)] border border-[var(--border-subtle)] transition-colors"
            >
              {isFullWidth ? (
                <Minimize2 className="w-3.5 h-3.5" />
              ) : (
                <Maximize2 className="w-3.5 h-3.5" />
              )}
            </button>
          )}
          {csvRows && csvRows.length > 0 && (
            <button
              type="button"
              onClick={() => exportRowsToCSV(csvFilename || 'chart_data.csv', csvRows)}
              title="Download CSV"
              aria-label={`Download ${title} as CSV`}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-main)] bg-[var(--bg-inset)] hover:border-[var(--border-strong)] border border-[var(--border-subtle)] transition-colors"
            >
              <Download className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">CSV</span>
            </button>
          )}
        </div>
      </div>

      <div className="w-full min-w-0">{children}</div>

      {editLayoutMode && widgetId && (
        <div
          onPointerDown={handleResizePointerDown}
          title="Drag vertically to resize chart height"
          className="hidden sm:flex items-center justify-center h-3 -mb-2 cursor-ns-resize text-[var(--text-muted)] hover:text-[#8B5CF6] select-none"
        >
          <span className="w-10 h-1 rounded-full bg-current opacity-40" />
        </div>
      )}
    </section>
  );
}
