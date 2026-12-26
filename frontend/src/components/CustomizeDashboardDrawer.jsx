import { useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  Check,
  Eye,
  EyeOff,
  LayoutGrid,
  Maximize2,
  Move,
  Palette,
  RotateCcw,
  Save,
  Sliders,
  X,
} from 'lucide-react';
import {
  CHART_PALETTES,
  SIZE_PRESETS,
  WIDGET_DEFINITIONS,
  useDashboardCustomization,
} from '../context/DashboardCustomizationContext';

const TABS = [
  { id: 'colors', label: 'Colors', icon: Palette },
  { id: 'sizes', label: 'Size', icon: Maximize2 },
  { id: 'layout', label: 'Layout', icon: LayoutGrid },
  { id: 'visibility', label: 'Show/Hide', icon: Eye },
  { id: 'reset', label: 'Save/Reset', icon: Sliders },
];

const COLOR_FIELDS = [
  { key: 'barColor', label: 'Bar Series' },
  { key: 'lineColor', label: 'Line Series' },
  { key: 'areaColor', label: 'Area Series' },
  { key: 'nightColor', label: 'Night Orders' },
  { key: 'dayColor', label: 'Day Orders' },
  { key: 'positiveColor', label: 'Positive Performance' },
  { key: 'negativeColor', label: 'Negative Performance' },
  { key: 'gridColor', label: 'Grid Lines' },
  { key: 'axisColor', label: 'Axis Labels' },
];

export default function CustomizeDashboardDrawer() {
  const {
    drawerOpen,
    setDrawerOpen,
    paletteId,
    rawColors,
    columns,
    editLayoutMode,
    widgetOrder,
    widgetSizes,
    visibility,
    applyPalette,
    updateColor,
    updatePieColor,
    applySizePreset,
    updateWidgetSize,
    toggleWidgetFullWidth,
    toggleWidgetVisibility,
    setColumns,
    setEditLayoutMode,
    moveWidgetBy,
    savePreferences,
    resetColors,
    resetSizes,
    resetLayout,
    restoreDefaults,
  } = useDashboardCustomization();

  const [activeTab, setActiveTab] = useState('colors');
  const [selectedWidget, setSelectedWidget] = useState(WIDGET_DEFINITIONS[0].id);
  const [confirmRestore, setConfirmRestore] = useState(false);

  if (!drawerOpen) return null;

  const currentWidgetSize = widgetSizes[selectedWidget] || {
    preset: 'medium',
    height: 280,
    colSpan: 1,
    fullWidth: false,
  };

  return (
    <aside
      aria-label="Customize Dashboard"
      className="fixed inset-y-0 right-0 z-50 w-full max-w-[410px] bg-[var(--bg-sidebar)] border-l border-[var(--border-subtle)] shadow-2xl flex flex-col"
    >
      {/* Header */}
      <div className="px-4 py-3.5 border-b border-[var(--border-subtle)] flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#8B5CF6]/15 border border-[#8B5CF6]/35 flex items-center justify-center">
            <Palette className="w-4 h-4 text-[#8B5CF6]" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-[var(--text-main)]">Customize Dashboard</h2>
            <p className="text-[11px] text-[var(--text-muted)]">
              Live preview · Saved to browser
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          aria-label="Close customization drawer"
          className="p-1.5 rounded-lg text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-inset)]"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Section Tabs */}
      <div className="px-2.5 py-2 border-b border-[var(--border-subtle)] grid grid-cols-5 gap-1 shrink-0 bg-[var(--bg-inset)]">
        {TABS.map(({ id, label, icon: Icon }) => {
          const active = activeTab === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`flex flex-col items-center justify-center gap-1 py-1.5 px-1 rounded-lg text-[10px] font-semibold transition-colors ${
                active
                  ? 'bg-[#8B5CF6] text-white'
                  : 'text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-card)]'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span className="truncate">{label}</span>
            </button>
          );
        })}
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-5 text-xs">
        {/* TAB 1: CHART COLORS */}
        {activeTab === 'colors' && (
          <>
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Predefined Palettes
              </p>
              <div className="grid grid-cols-2 gap-2">
                {CHART_PALETTES.map((pal) => {
                  const isActive = paletteId === pal.id;
                  return (
                    <button
                      key={pal.id}
                      type="button"
                      onClick={() => applyPalette(pal.id)}
                      className={`p-2.5 rounded-xl border text-left transition-all space-y-2 ${
                        isActive
                          ? 'border-[#8B5CF6] bg-[#8B5CF6]/10'
                          : 'border-[var(--border-subtle)] bg-[var(--bg-card)] hover:border-[var(--border-strong)]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-[11px] text-[var(--text-main)] truncate">
                          {pal.name}
                        </span>
                        {isActive && <Check className="w-3.5 h-3.5 text-[#8B5CF6] shrink-0" />}
                      </div>
                      <div className="flex items-center gap-1">
                        {[
                          pal.colors.nightColor,
                          pal.colors.dayColor,
                          pal.colors.positiveColor,
                          pal.colors.negativeColor,
                        ].map((hex, i) => (
                          <span
                            key={i}
                            className="w-4 h-4 rounded-full border border-black/15"
                            style={{ backgroundColor: hex }}
                          />
                        ))}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Custom Series & Axis Colors
              </p>
              <div className="space-y-2">
                {COLOR_FIELDS.map(({ key, label }) => (
                  <label
                    key={key}
                    className="flex items-center justify-between gap-3 px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)]"
                  >
                    <span className="font-medium text-[var(--text-secondary)]">{label}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-mono text-[var(--text-muted)] uppercase">
                        {rawColors[key]}
                      </span>
                      <input
                        type="color"
                        aria-label={`${label} color`}
                        value={rawColors[key] || '#8B5CF6'}
                        onChange={(e) => updateColor(key, e.target.value)}
                        className="w-7 h-7 rounded cursor-pointer border-0 bg-transparent p-0"
                      />
                    </div>
                  </label>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Pie / Donut Series Palette
              </p>
              <div className="grid grid-cols-4 gap-2">
                {(rawColors.piePalette || []).map((hex, idx) => (
                  <label
                    key={idx}
                    className="flex flex-col items-center gap-1 p-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)]"
                  >
                    <input
                      type="color"
                      aria-label={`Pie slice ${idx + 1} color`}
                      value={hex}
                      onChange={(e) => updatePieColor(idx, e.target.value)}
                      className="w-7 h-7 rounded cursor-pointer border-0 bg-transparent p-0"
                    />
                    <span className="text-[10px] font-mono text-[var(--text-muted)]">
                      #{idx + 1}
                    </span>
                  </label>
                ))}
              </div>
            </div>
          </>
        )}

        {/* TAB 2: CHART SIZE */}
        {activeTab === 'sizes' && (
          <div className="space-y-4">
            <label className="block space-y-1.5">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Select Chart Widget
              </span>
              <select
                value={selectedWidget}
                onChange={(e) => setSelectedWidget(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-2 text-xs text-[var(--text-main)]"
              >
                {WIDGET_DEFINITIONS.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.label}
                  </option>
                ))}
              </select>
            </label>

            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Size Presets
              </p>
              <div className="grid grid-cols-2 gap-2">
                {Object.entries(SIZE_PRESETS).map(([key, spec]) => {
                  const active = currentWidgetSize.preset === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => applySizePreset(selectedWidget, key)}
                      className={`px-3 py-2 rounded-lg border text-left transition-colors ${
                        active
                          ? 'border-[#8B5CF6] bg-[#8B5CF6]/15 text-[var(--text-main)]'
                          : 'border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)] hover:border-[var(--border-strong)]'
                      }`}
                    >
                      <p className="font-semibold">{spec.label}</p>
                      <p className="text-[10px] text-[var(--text-muted)]">
                        {spec.height}px · {spec.colSpan} col
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2 p-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]">
              <div className="flex items-center justify-between">
                <span className="font-medium text-[var(--text-secondary)]">Chart Height</span>
                <span className="font-mono text-[var(--text-main)] tabular-nums">
                  {currentWidgetSize.height}px
                </span>
              </div>
              <input
                type="range"
                min={200}
                max={520}
                step={10}
                value={currentWidgetSize.height}
                onChange={(e) =>
                  updateWidgetSize(selectedWidget, {
                    preset: 'custom',
                    height: Number(e.target.value),
                  })
                }
                className="w-full accent-[#8B5CF6]"
              />
            </div>

            <div className="flex items-center justify-between p-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]">
              <div>
                <p className="font-medium text-[var(--text-main)]">Full Width Span</p>
                <p className="text-[10px] text-[var(--text-muted)]">
                  Expand widget across all columns
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={Boolean(currentWidgetSize.fullWidth)}
                onClick={() => toggleWidgetFullWidth(selectedWidget)}
                className={`w-10 h-5 rounded-full transition-colors p-0.5 ${
                  currentWidgetSize.fullWidth ? 'bg-[#8B5CF6]' : 'bg-[var(--border-strong)]'
                }`}
              >
                <span
                  className={`block w-4 h-4 rounded-full bg-white transition-transform ${
                    currentWidgetSize.fullWidth ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>
          </div>
        )}

        {/* TAB 3: DASHBOARD LAYOUT */}
        {activeTab === 'layout' && (
          <div className="space-y-4">
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Desktop Grid Columns
              </p>
              <div className="grid grid-cols-3 gap-2">
                {[1, 2, 3].map((n) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => setColumns(n)}
                    className={`py-2 rounded-lg border font-semibold transition-colors ${
                      columns === n
                        ? 'border-[#8B5CF6] bg-[#8B5CF6]/15 text-[var(--text-main)]'
                        : 'border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)]'
                    }`}
                  >
                    {n} {n === 1 ? 'Col' : 'Cols'}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between p-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]">
              <div className="flex items-start gap-2.5">
                <Move className="w-4 h-4 text-[#8B5CF6] mt-0.5 shrink-0" />
                <div>
                  <p className="font-semibold text-[var(--text-main)]">
                    Edit Layout / Drag & Resize
                  </p>
                  <p className="text-[10px] text-[var(--text-muted)]">
                    Enable drag-and-drop & corner resize handles on charts
                  </p>
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={editLayoutMode}
                onClick={() => setEditLayoutMode(!editLayoutMode)}
                className={`w-10 h-5 rounded-full transition-colors p-0.5 shrink-0 ${
                  editLayoutMode ? 'bg-[#8B5CF6]' : 'bg-[var(--border-strong)]'
                }`}
              >
                <span
                  className={`block w-4 h-4 rounded-full bg-white transition-transform ${
                    editLayoutMode ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Widget Order
              </p>
              <div className="space-y-1.5">
                {widgetOrder.map((id, idx) => {
                  const def = WIDGET_DEFINITIONS.find((w) => w.id === id);
                  if (!def) return null;
                  return (
                    <div
                      key={id}
                      className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)]"
                    >
                      <span className="truncate font-medium text-[var(--text-secondary)]">
                        {idx + 1}. {def.label}
                      </span>
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          disabled={idx === 0}
                          onClick={() => moveWidgetBy(id, -1)}
                          aria-label={`Move ${def.label} up`}
                          className="p-1 rounded border border-[var(--border-subtle)] disabled:opacity-35 hover:bg-[var(--bg-inset)]"
                        >
                          <ArrowUp className="w-3 h-3" />
                        </button>
                        <button
                          type="button"
                          disabled={idx === widgetOrder.length - 1}
                          onClick={() => moveWidgetBy(id, 1)}
                          aria-label={`Move ${def.label} down`}
                          className="p-1 rounded border border-[var(--border-subtle)] disabled:opacity-35 hover:bg-[var(--bg-inset)]"
                        >
                          <ArrowDown className="w-3 h-3" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* TAB 4: CHART VISIBILITY */}
        {activeTab === 'visibility' && (
          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Show / Hide Visualizations
            </p>
            {WIDGET_DEFINITIONS.map((w) => {
              const visible = visibility[w.id] ?? true;
              return (
                <div
                  key={w.id}
                  className="flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {visible ? (
                      <Eye className="w-4 h-4 text-[#22C55E] shrink-0" />
                    ) : (
                      <EyeOff className="w-4 h-4 text-[var(--text-muted)] shrink-0" />
                    )}
                    <span className="truncate font-medium text-[var(--text-main)]">
                      {w.label}
                    </span>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={visible}
                    onClick={() => toggleWidgetVisibility(w.id)}
                    className={`w-10 h-5 rounded-full transition-colors p-0.5 shrink-0 ${
                      visible ? 'bg-[#8B5CF6]' : 'bg-[var(--border-strong)]'
                    }`}
                  >
                    <span
                      className={`block w-4 h-4 rounded-full bg-white transition-transform ${
                        visible ? 'translate-x-5' : 'translate-x-0'
                      }`}
                    />
                  </button>
                </div>
              );
            })}
          </div>
        )}

        {/* TAB 5: SAVE & RESET */}
        {activeTab === 'reset' && (
          <div className="space-y-3">
            <button
              type="button"
              onClick={savePreferences}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-[#8B5CF6] hover:bg-[#7C3AED] text-white transition-colors"
            >
              <Save className="w-4 h-4" />
              Save My Preferences
            </button>

            <div className="pt-2 space-y-2 border-t border-[var(--border-subtle)]">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Granular Resets
              </p>
              <button
                type="button"
                onClick={resetColors}
                className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] hover:border-[var(--border-strong)] text-[var(--text-secondary)]"
              >
                <span>Reset Chart Colors</span>
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={resetSizes}
                className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] hover:border-[var(--border-strong)] text-[var(--text-secondary)]"
              >
                <span>Reset Chart Sizes</span>
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={resetLayout}
                className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] hover:border-[var(--border-strong)] text-[var(--text-secondary)]"
              >
                <span>Reset Dashboard Layout</span>
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="pt-3 border-t border-[var(--border-subtle)]">
              {!confirmRestore ? (
                <button
                  type="button"
                  onClick={() => setConfirmRestore(true)}
                  className="w-full px-4 py-2.5 rounded-xl text-xs font-semibold border border-[#EF4444]/40 bg-[#EF4444]/10 text-[#EF4444] hover:bg-[#EF4444]/20 transition-colors"
                >
                  Restore Default Dashboard
                </button>
              ) : (
                <div className="p-3 rounded-xl border border-[#EF4444]/50 bg-[#EF4444]/10 space-y-2.5">
                  <p className="text-xs font-semibold text-[var(--text-main)]">
                    Reset all colors, sizes, layout, and visibility?
                  </p>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        restoreDefaults();
                        setConfirmRestore(false);
                      }}
                      className="flex-1 py-1.5 rounded-lg bg-[#EF4444] text-white font-semibold"
                    >
                      Confirm Reset
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmRestore(false)}
                      className="flex-1 py-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)]"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
