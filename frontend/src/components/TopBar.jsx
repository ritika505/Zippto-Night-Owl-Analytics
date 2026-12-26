import { useState } from 'react';
import { useLocation } from 'react-router-dom';
import {
  Info,
  Menu,
  Moon,
  Palette,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Sun,
  User,
} from 'lucide-react';
import { useFilters } from '../context/FilterContext';
import { useTheme } from '../context/ThemeContext';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';
import { NAV_ITEMS } from './Sidebar';

export default function TopBar({ onOpenMobileMenu }) {
  const location = useLocation();
  const { isDark, toggleTheme } = useTheme();
  const { drawerOpen, setDrawerOpen } = useDashboardCustomization();
  const {
    filters,
    updateFilter,
    resetFilters,
    activeFilterCount,
    meta,
    searchQuery,
    setSearchQuery,
  } = useFilters();
  const [showMoreFilters, setShowMoreFilters] = useState(false);
  const [showInfo, setShowInfo] = useState(false);

  const currentItem = NAV_ITEMS.find((n) =>
    n.end ? location.pathname === n.to : location.pathname.startsWith(n.to)
  );
  const pageTitle = currentItem?.label || 'Executive Overview';
  const showGlobalFilters = !['/data-quality', '/forecast', '/ask'].includes(location.pathname);

  return (
    <header className="sticky top-0 z-20 bg-[#0B1020]/90 backdrop-blur-md border-b border-[#1E2B45]">
      <div className="px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
        {/* Left: mobile menu + title */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            className="lg:hidden p-2 rounded-lg text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-[#151F35] border border-[#22304D]"
            aria-label="Open navigation menu"
          >
            <Menu className="w-4 h-4" />
          </button>
          <div className="min-w-0">
            <h1 className="text-base sm:text-lg font-bold text-[#F8FAFC] truncate leading-tight">
              {pageTitle}
            </h1>
            <p className="text-[11px] text-[#94A3B8] hidden sm:block truncate">
              Night Delivery Intelligence Platform · IST (Asia/Kolkata)
            </p>
          </div>
        </div>

        {/* Right: compact controls */}
        <div className="flex items-center gap-2 shrink-0">
          {showGlobalFilters && (
            <>
              <select
                aria-label="Filter by city"
                value={filters.city}
                onChange={(e) => updateFilter('city', e.target.value)}
                className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-2 focus:outline-none focus:border-[#8B5CF6]"
              >
                <option value="All">All Cities</option>
                {(meta?.cities || ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad']).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>

              <button
                type="button"
                onClick={() => setShowMoreFilters((s) => !s)}
                className={`inline-flex items-center gap-1.5 px-2.5 py-2 rounded-lg text-xs font-medium border transition-colors ${
                  showMoreFilters || activeFilterCount > 0
                    ? 'bg-[#8B5CF6]/15 text-[#E2E8F0] border-[#8B5CF6]/45'
                    : 'bg-[#151F35] text-[#CBD5E1] border-[#22304D] hover:bg-[#1B2742]'
                }`}
              >
                <SlidersHorizontal className="w-3.5 h-3.5" />
                <span className="hidden md:inline">Filters</span>
                {activeFilterCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-[#8B5CF6] text-white font-semibold">
                    {activeFilterCount}
                  </span>
                )}
              </button>
            </>
          )}

          {/* Contextual search box on tables pages */}
          {['/unit-economics', '/data-quality'].includes(location.pathname) && (
            <div className="relative hidden md:block">
              <Search className="w-3.5 h-3.5 text-[#64748B] absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search table..."
                className="bg-[#151F35] border border-[#22304D] rounded-lg pl-8 pr-3 py-1.5 text-xs text-[#F8FAFC] placeholder-[#64748B] w-40 focus:outline-none focus:border-[#8B5CF6]"
              />
            </div>
          )}

          {/* Customize Dashboard drawer toggle */}
          <button
            type="button"
            onClick={() => setDrawerOpen((o) => !o)}
            aria-label="Customize Dashboard"
            className={`inline-flex items-center gap-1.5 px-2.5 py-2 rounded-lg text-xs font-medium border transition-colors ${
              drawerOpen
                ? 'bg-[#8B5CF6]/20 text-[#8B5CF6] border-[#8B5CF6]/50'
                : 'bg-[#151F35] text-[#CBD5E1] border-[#22304D] hover:bg-[#1B2742]'
            }`}
          >
            <Palette className="w-3.5 h-3.5" />
            <span className="hidden md:inline">Customize Dashboard</span>
          </button>

          {/* Light / Dark mode toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            className="p-2 rounded-lg bg-[#151F35] hover:bg-[#1B2742] border border-[#22304D] text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
          >
            {isDark ? <Sun className="w-4 h-4 text-[#F59E0B]" /> : <Moon className="w-4 h-4 text-[#7C3AED]" />}
          </button>

          {/* Info popover toggle */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowInfo((v) => !v)}
              aria-label="Methodology note"
              className="p-2 rounded-lg bg-[#151F35] hover:bg-[#1B2742] border border-[#22304D] text-[#94A3B8] hover:text-[#F8FAFC]"
            >
              <Info className="w-4 h-4" />
            </button>
            {showInfo && (
              <div className="absolute right-0 mt-2 w-80 p-3.5 rounded-xl bg-[#10182B] border border-[#2B3B5E] shadow-2xl text-xs text-[#CBD5E1] space-y-2 z-50">
                <p className="font-semibold text-[#F8FAFC]">Analytical Scope & Definitions</p>
                <p>
                  <strong className="text-[#A78BFA]">Night:</strong> 00:00–03:59 IST ·{' '}
                  <strong className="text-[#38BDF8]">Launch:</strong> 28 Sep 2026 (Week 9).
                </p>
                <p>
                  All KPIs are queried live from <code>zippto.duckdb</code> (316,981 delivered orders).
                  Refunds are attributed to their parent order timestamp.
                </p>
                <p className="text-[#F59E0B]">
                  Contribution Margin excludes corporate overhead, marketing, tech, and daytime leases.
                </p>
              </div>
            )}
          </div>

          {/* Local workspace indicator (no fake auth) */}
          <div
            title="Local Analytics Session (No Login Required)"
            className="hidden sm:flex items-center gap-2 pl-2 pr-2.5 py-1.5 rounded-lg bg-[#151F35] border border-[#22304D]"
          >
            <div className="w-6 h-6 rounded-full bg-[#38BDF8]/15 text-[#38BDF8] flex items-center justify-center">
              <User className="w-3.5 h-3.5" />
            </div>
            <span className="text-xs font-medium text-[#CBD5E1] hidden xl:inline">
              Analyst View
            </span>
          </div>
        </div>
      </div>

      {/* Expandable secondary global filter bar */}
      {showGlobalFilters && showMoreFilters && (
        <div className="px-4 sm:px-6 py-3 border-t border-[#1E2B45] bg-[#0F1629] flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-[11px] text-[#94A3B8]">
            Week
            <select
              value={filters.week}
              onChange={(e) => updateFilter('week', e.target.value)}
              className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-1.5"
            >
              <option value="">Default (Wk 9–16)</option>
              {(meta?.weeks || []).map((w) => (
                <option key={w.week_num} value={w.week_num}>
                  Week {w.week_num} ({w.start_date.slice(5)}–{w.end_date.slice(5)})
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-[11px] text-[#94A3B8]">
            Start Date
            <input
              type="date"
              value={filters.start_date}
              min={meta?.summary?.min_date || '2026-08-03'}
              max={meta?.summary?.max_date || '2026-11-22'}
              onChange={(e) => updateFilter('start_date', e.target.value)}
              className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-1.5"
            />
          </label>

          <label className="flex flex-col gap-1 text-[11px] text-[#94A3B8]">
            End Date
            <input
              type="date"
              value={filters.end_date}
              min={meta?.summary?.min_date || '2026-08-03'}
              max={meta?.summary?.max_date || '2026-11-22'}
              onChange={(e) => updateFilter('end_date', e.target.value)}
              className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-1.5"
            />
          </label>

          <label className="flex flex-col gap-1 text-[11px] text-[#94A3B8]">
            Day / Night
            <select
              value={filters.time_band}
              onChange={(e) => updateFilter('time_band', e.target.value)}
              className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-1.5"
            >
              <option value="All">All Orders</option>
              <option value="Night">Night (00:00–03:59)</option>
              <option value="Day">Day (06:00–23:59)</option>
            </select>
          </label>

          <label className="flex flex-col gap-1 text-[11px] text-[#94A3B8]">
            Hour Band
            <select
              value={filters.hour_band}
              onChange={(e) => updateFilter('hour_band', e.target.value)}
              className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-1.5"
            >
              {(meta?.hour_bands || [{ value: 'all', label: 'All Hours (IST)' }]).map((h) => (
                <option key={h.value} value={h.value}>
                  {h.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1 text-[11px] text-[#94A3B8]">
            Experiment Group
            <select
              value={filters.experiment_group}
              onChange={(e) => updateFilter('experiment_group', e.target.value)}
              className="bg-[#151F35] border border-[#22304D] text-[#F8FAFC] text-xs rounded-lg px-2.5 py-1.5"
            >
              <option value="All">All Users</option>
              <option value="free_delivery">Free Delivery (Treat)</option>
              <option value="control">Control (₹25 Fee)</option>
            </select>
          </label>

          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#151F35] hover:bg-[#1E2B48] border border-[#22304D] text-[#CBD5E1] ml-auto"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Filters
          </button>
        </div>
      )}
    </header>
  );
}
