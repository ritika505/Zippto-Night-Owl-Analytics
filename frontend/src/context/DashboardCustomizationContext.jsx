import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useTheme } from './ThemeContext';

const STORAGE_KEY = 'zippto_dashboard_customization_v1';
const SCHEMA_VERSION = 1;

export const CHART_PALETTES = [
  {
    id: 'zippto_default',
    name: 'Default Zippto Theme',
    colors: {
      barColor: '#38BDF8',
      lineColor: '#8B5CF6',
      areaColor: '#38BDF8',
      piePalette: ['#38BDF8', '#8B5CF6', '#22C55E', '#F59E0B'],
      nightColor: '#8B5CF6',
      dayColor: '#38BDF8',
      positiveColor: '#22C55E',
      negativeColor: '#EF4444',
      gridColor: '#1E2B45',
      axisColor: '#94A3B8',
    },
  },
  {
    id: 'purple_blue',
    name: 'Purple & Blue',
    colors: {
      barColor: '#6366F1',
      lineColor: '#A855F7',
      areaColor: '#3B82F6',
      piePalette: ['#6366F1', '#A855F7', '#3B82F6', '#06B6D4'],
      nightColor: '#A855F7',
      dayColor: '#3B82F6',
      positiveColor: '#22C55E',
      negativeColor: '#F43F5E',
      gridColor: '#1E2B45',
      axisColor: '#94A3B8',
    },
  },
  {
    id: 'ocean',
    name: 'Ocean',
    colors: {
      barColor: '#0EA5E9',
      lineColor: '#06B6D4',
      areaColor: '#0284C7',
      piePalette: ['#0EA5E9', '#06B6D4', '#14B8A6', '#38BDF8'],
      nightColor: '#0284C7',
      dayColor: '#22D3EE',
      positiveColor: '#10B981',
      negativeColor: '#F43F5E',
      gridColor: '#1E2B45',
      axisColor: '#94A3B8',
    },
  },
  {
    id: 'emerald',
    name: 'Emerald',
    colors: {
      barColor: '#10B981',
      lineColor: '#14B8A6',
      areaColor: '#059669',
      piePalette: ['#10B981', '#14B8A6', '#34D399', '#0EA5E9'],
      nightColor: '#059669',
      dayColor: '#34D399',
      positiveColor: '#22C55E',
      negativeColor: '#EF4444',
      gridColor: '#1E2B45',
      axisColor: '#94A3B8',
    },
  },
  {
    id: 'sunset',
    name: 'Sunset',
    colors: {
      barColor: '#F97316',
      lineColor: '#EC4899',
      areaColor: '#FB923C',
      piePalette: ['#F97316', '#EC4899', '#F59E0B', '#A855F7'],
      nightColor: '#EC4899',
      dayColor: '#F97316',
      positiveColor: '#22C55E',
      negativeColor: '#EF4444',
      gridColor: '#1E2B45',
      axisColor: '#94A3B8',
    },
  },
  {
    id: 'monochrome',
    name: 'Monochrome',
    colors: {
      barColor: '#64748B',
      lineColor: '#94A3B8',
      areaColor: '#475569',
      piePalette: ['#475569', '#64748B', '#94A3B8', '#CBD5E1'],
      nightColor: '#475569',
      dayColor: '#94A3B8',
      positiveColor: '#16A34A',
      negativeColor: '#DC2626',
      gridColor: '#1E2B45',
      axisColor: '#94A3B8',
    },
  },
];

export const SIZE_PRESETS = {
  small: { label: 'Small', height: 220, colSpan: 1 },
  medium: { label: 'Medium', height: 280, colSpan: 1 },
  large: { label: 'Large', height: 350, colSpan: 2 },
  xlarge: { label: 'Extra Large', height: 430, colSpan: 3 },
};

export const WIDGET_DEFINITIONS = [
  { id: 'overview_trend', label: 'Night vs Day Order Trend', page: 'Executive Overview', defaultHeight: 290, defaultPreset: 'medium', defaultColSpan: 1 },
  { id: 'overview_net_gmv_city', label: 'Net GMV by City', page: 'Executive Overview', defaultHeight: 290, defaultPreset: 'medium', defaultColSpan: 1 },
  { id: 'overview_cm_city', label: 'Contribution Margin by City', page: 'Executive Overview', defaultHeight: 260, defaultPreset: 'medium', defaultColSpan: 1 },
  { id: 'overview_aov_comparison', label: 'Night vs Day AOV', page: 'Executive Overview', defaultHeight: 260, defaultPreset: 'medium', defaultColSpan: 1 },
  { id: 'overview_hourly', label: 'Orders by Hour (IST)', page: 'Executive Overview', defaultHeight: 260, defaultPreset: 'medium', defaultColSpan: 1 },
  { id: 'overview_insights', label: 'Key Business Insights', page: 'Executive Overview', defaultHeight: 220, defaultPreset: 'medium', defaultColSpan: 2, fullWidthDefault: true },
];

function buildDefaultSizes() {
  const sizes = {};
  WIDGET_DEFINITIONS.forEach((w) => {
    sizes[w.id] = {
      preset: w.defaultPreset,
      height: w.defaultHeight,
      colSpan: w.defaultColSpan || 1,
      fullWidth: Boolean(w.fullWidthDefault),
    };
  });
  return sizes;
}

function buildDefaultVisibility() {
  const vis = {};
  WIDGET_DEFINITIONS.forEach((w) => {
    vis[w.id] = true;
  });
  return vis;
}

export function getDefaultCustomizationState() {
  return {
    version: SCHEMA_VERSION,
    paletteId: 'zippto_default',
    colors: { ...CHART_PALETTES[0].colors },
    columns: 2,
    editLayoutMode: false,
    widgetOrder: WIDGET_DEFINITIONS.map((w) => w.id),
    widgetSizes: buildDefaultSizes(),
    visibility: buildDefaultVisibility(),
  };
}

function loadSavedState() {
  const defaults = getDefaultCustomizationState();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults;
    const parsed = JSON.parse(raw);
    if (!parsed || parsed.version !== SCHEMA_VERSION) return defaults;

    const validIds = new Set(WIDGET_DEFINITIONS.map((w) => w.id));
    const savedOrder = Array.isArray(parsed.widgetOrder)
      ? parsed.widgetOrder.filter((id) => validIds.has(id))
      : [];
    const missingIds = defaults.widgetOrder.filter((id) => !savedOrder.includes(id));

    return {
      ...defaults,
      paletteId: parsed.paletteId || defaults.paletteId,
      colors: { ...defaults.colors, ...(parsed.colors || {}) },
      columns: [1, 2, 3].includes(parsed.columns) ? parsed.columns : defaults.columns,
      editLayoutMode: false,
      widgetOrder: [...savedOrder, ...missingIds],
      widgetSizes: { ...defaults.widgetSizes, ...(parsed.widgetSizes || {}) },
      visibility: { ...defaults.visibility, ...(parsed.visibility || {}) },
    };
  } catch {
    return defaults;
  }
}

const DashboardCustomizationContext = createContext(null);

export function DashboardCustomizationProvider({ children }) {
  const { isDark } = useTheme();
  const [state, setState] = useState(loadSavedState);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [toastMessage, setToastMessage] = useState(null);

  useEffect(() => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ ...state, editLayoutMode: false })
      );
    } catch {
      // ignore storage quota errors
    }
  }, [state]);

  const showToast = useCallback((msg) => {
    setToastMessage(msg);
    setTimeout(() => {
      setToastMessage((curr) => (curr === msg ? null : curr));
    }, 2600);
  }, []);

  const applyPalette = useCallback((paletteId) => {
    const pal = CHART_PALETTES.find((p) => p.id === paletteId);
    if (!pal) return;
    setState((prev) => ({
      ...prev,
      paletteId: pal.id,
      colors: {
        ...pal.colors,
        piePalette: [...pal.colors.piePalette],
      },
    }));
  }, []);

  const updateColor = useCallback((key, value) => {
    setState((prev) => ({
      ...prev,
      paletteId: 'custom',
      colors: {
        ...prev.colors,
        [key]: value,
      },
    }));
  }, []);

  const updatePieColor = useCallback((index, value) => {
    setState((prev) => {
      const nextPie = [...(prev.colors.piePalette || [])];
      nextPie[index] = value;
      return {
        ...prev,
        paletteId: 'custom',
        colors: {
          ...prev.colors,
          piePalette: nextPie,
        },
      };
    });
  }, []);

  const updateWidgetSize = useCallback((widgetId, patch) => {
    setState((prev) => {
      const current = prev.widgetSizes[widgetId] || { preset: 'medium', height: 280, colSpan: 1, fullWidth: false };
      return {
        ...prev,
        widgetSizes: {
          ...prev.widgetSizes,
          [widgetId]: { ...current, ...patch },
        },
      };
    });
  }, []);

  const applySizePreset = useCallback((widgetId, presetKey) => {
    const spec = SIZE_PRESETS[presetKey];
    if (!spec) return;
    updateWidgetSize(widgetId, {
      preset: presetKey,
      height: spec.height,
      colSpan: spec.colSpan,
      fullWidth: presetKey === 'xlarge',
    });
  }, [updateWidgetSize]);

  const toggleWidgetFullWidth = useCallback((widgetId) => {
    setState((prev) => {
      const curr = prev.widgetSizes[widgetId] || { preset: 'medium', height: 280, colSpan: 1, fullWidth: false };
      return {
        ...prev,
        widgetSizes: {
          ...prev.widgetSizes,
          [widgetId]: { ...curr, fullWidth: !curr.fullWidth },
        },
      };
    });
  }, []);

  const toggleWidgetVisibility = useCallback((widgetId) => {
    setState((prev) => ({
      ...prev,
      visibility: {
        ...prev.visibility,
        [widgetId]: !(prev.visibility[widgetId] ?? true),
      },
    }));
  }, []);

  const setColumns = useCallback((cols) => {
    if (![1, 2, 3].includes(cols)) return;
    setState((prev) => ({ ...prev, columns: cols }));
  }, []);

  const setEditLayoutMode = useCallback((enabled) => {
    setState((prev) => ({ ...prev, editLayoutMode: Boolean(enabled) }));
  }, []);

  const reorderWidgets = useCallback((sourceId, targetId) => {
    if (!sourceId || !targetId || sourceId === targetId) return;
    setState((prev) => {
      const order = [...prev.widgetOrder];
      const fromIdx = order.indexOf(sourceId);
      const toIdx = order.indexOf(targetId);
      if (fromIdx === -1 || toIdx === -1) return prev;
      const [moved] = order.splice(fromIdx, 1);
      order.splice(toIdx, 0, moved);
      return { ...prev, widgetOrder: order };
    });
  }, []);

  const moveWidgetBy = useCallback((widgetId, delta) => {
    setState((prev) => {
      const order = [...prev.widgetOrder];
      const idx = order.indexOf(widgetId);
      const nextIdx = idx + delta;
      if (idx === -1 || nextIdx < 0 || nextIdx >= order.length) return prev;
      const [moved] = order.splice(idx, 1);
      order.splice(nextIdx, 0, moved);
      return { ...prev, widgetOrder: order };
    });
  }, []);

  const savePreferences = useCallback(() => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ ...state, editLayoutMode: false })
      );
      showToast('Dashboard preferences saved.');
    } catch {
      showToast('Unable to save preferences to browser storage.');
    }
  }, [state, showToast]);

  const resetColors = useCallback(() => {
    setState((prev) => ({
      ...prev,
      paletteId: 'zippto_default',
      colors: {
        ...CHART_PALETTES[0].colors,
        piePalette: [...CHART_PALETTES[0].colors.piePalette],
      },
    }));
    showToast('Chart colors reset to default.');
  }, [showToast]);

  const resetSizes = useCallback(() => {
    setState((prev) => ({
      ...prev,
      widgetSizes: buildDefaultSizes(),
    }));
    showToast('Chart sizes reset to default.');
  }, [showToast]);

  const resetLayout = useCallback(() => {
    setState((prev) => ({
      ...prev,
      columns: 2,
      editLayoutMode: false,
      widgetOrder: WIDGET_DEFINITIONS.map((w) => w.id),
      visibility: buildDefaultVisibility(),
    }));
    showToast('Dashboard layout & visibility reset.');
  }, [showToast]);

  const restoreDefaults = useCallback(() => {
    setState(getDefaultCustomizationState());
    showToast('Default dashboard restored.');
  }, [showToast]);

  // Theme-safe resolved colors: preserve user series colors while ensuring grid/axis contrast in Light/Dark mode
  const resolvedColors = useMemo(() => {
    const c = state.colors;
    const defaultGrid = '#1E2B45';
    const defaultAxis = '#94A3B8';
    return {
      ...c,
      gridColor: !isDark && c.gridColor === defaultGrid ? '#E2E8F0' : c.gridColor,
      axisColor: !isDark && c.axisColor === defaultAxis ? '#475569' : c.axisColor,
    };
  }, [state.colors, isDark]);

  const value = useMemo(
    () => ({
      ...state,
      colors: resolvedColors,
      rawColors: state.colors,
      drawerOpen,
      setDrawerOpen,
      toastMessage,
      applyPalette,
      updateColor,
      updatePieColor,
      updateWidgetSize,
      applySizePreset,
      toggleWidgetFullWidth,
      toggleWidgetVisibility,
      setColumns,
      setEditLayoutMode,
      reorderWidgets,
      moveWidgetBy,
      savePreferences,
      resetColors,
      resetSizes,
      resetLayout,
      restoreDefaults,
    }),
    [
      state,
      resolvedColors,
      drawerOpen,
      toastMessage,
      applyPalette,
      updateColor,
      updatePieColor,
      updateWidgetSize,
      applySizePreset,
      toggleWidgetFullWidth,
      toggleWidgetVisibility,
      setColumns,
      setEditLayoutMode,
      reorderWidgets,
      moveWidgetBy,
      savePreferences,
      resetColors,
      resetSizes,
      resetLayout,
      restoreDefaults,
    ]
  );

  return (
    <DashboardCustomizationContext.Provider value={value}>
      {children}
      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 right-5 z-[60] px-4 py-2.5 rounded-xl bg-[#8B5CF6] text-white text-xs font-semibold shadow-xl border border-white/15"
        >
          {toastMessage}
        </div>
      )}
    </DashboardCustomizationContext.Provider>
  );
}

export function useDashboardCustomization() {
  const ctx = useContext(DashboardCustomizationContext);
  if (!ctx) {
    throw new Error('useDashboardCustomization must be used inside DashboardCustomizationProvider');
  }
  return ctx;
}
