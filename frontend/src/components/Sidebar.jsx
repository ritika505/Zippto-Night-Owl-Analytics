import { NavLink } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  CircleDollarSign,
  Database,
  FlaskConical,
  LayoutDashboard,
  MoonStar,
  TrendingUp,
  Users,
  X,
} from 'lucide-react';
import { useFilters } from '../context/FilterContext';

export const NAV_ITEMS = [
  { to: '/', label: 'Executive Overview', icon: LayoutDashboard, end: true },
  { to: '/performance', label: 'Business Performance', icon: BarChart3 },
  { to: '/unit-economics', label: 'Unit Economics', icon: CircleDollarSign },
  { to: '/experiment', label: 'Experiment Analysis', icon: FlaskConical },
  { to: '/customers', label: 'Customer Insights', icon: Users },
  { to: '/data-quality', label: 'Data Quality', icon: Database },
  { to: '/forecast', label: 'Demand Forecast', icon: TrendingUp },
  { to: '/ask', label: 'AI Assistant', icon: Bot },
];

export default function Sidebar({ collapsed, setCollapsed, mobileOpen, setMobileOpen }) {
  const { meta, metaError } = useFilters();

  const refreshLabel = meta?.last_refresh_utc
    ? new Date(meta.last_refresh_utc).toLocaleString('en-IN', {
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
      })
    : '—';

  const isConnected = Boolean(meta && !metaError);

  const navContent = (
    <div className="flex flex-col h-full bg-[#10182B] border-r border-[#1F2C47]">
      {/* Brand header */}
      <div className="flex items-center justify-between px-4 h-16 border-b border-[#1F2C47] shrink-0">
        <div className={`flex items-center gap-2.5 min-w-0 ${collapsed ? 'justify-center w-full' : ''}`}>
          <div className="w-8 h-8 rounded-lg bg-[#8B5CF6]/15 border border-[#8B5CF6]/40 flex items-center justify-center shrink-0">
            <MoonStar className="w-4 h-4 text-[#A78BFA]" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="text-[13px] font-bold tracking-wide text-[#F8FAFC] leading-tight truncate">
                ZIPPTO NIGHT OWL
              </p>
              <p className="text-[10px] text-[#94A3B8] truncate">
                Intelligence Platform
              </p>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-[#1A2640]"
          aria-label="Close navigation menu"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Navigation links */}
      <nav className="flex-1 overflow-y-auto px-2.5 py-4 space-y-1" aria-label="Main navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            title={collapsed ? label : undefined}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-[13px] font-medium transition-colors ${
                collapsed ? 'justify-center' : ''
              } ${
                isActive
                  ? 'bg-[#8B5CF6]/15 text-[#F8FAFC] border border-[#8B5CF6]/35'
                  : 'text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-[#162038] border border-transparent'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={`w-4 h-4 shrink-0 ${
                    isActive ? 'text-[#A78BFA]' : 'text-[#7C8BA6]'
                  }`}
                />
                {!collapsed && <span className="truncate">{label}</span>}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Collapse toggle (desktop) */}
      <div className="hidden lg:flex px-2.5 py-2 border-t border-[#1F2C47]">
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="w-full flex items-center justify-center gap-2 px-2 py-1.5 rounded-lg text-xs text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-[#162038] transition-colors"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          {!collapsed && <span>Collapse</span>}
        </button>
      </div>

      {/* System status footer */}
      {!collapsed ? (
        <div className="px-4 py-3.5 border-t border-[#1F2C47] space-y-2 text-[11px] bg-[#0D1425]">
          <div className="flex items-center justify-between">
            <span className="text-[#94A3B8] flex items-center gap-1.5">
              <Activity className="w-3 h-3" /> Backend API
            </span>
            <span
              className={`font-semibold flex items-center gap-1.5 ${
                isConnected ? 'text-[#22C55E]' : 'text-[#EF4444]'
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  isConnected ? 'bg-[#22C55E]' : 'bg-[#EF4444]'
                }`}
              />
              {isConnected ? 'Live' : 'Offline'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[#94A3B8]">Dataset</span>
            <span className="text-[#F8FAFC] font-medium">
              {meta?.dataset_status || 'Checking...'}
              {meta?.parity_total ? ` (${meta.parity_passed}/${meta.parity_total})` : ''}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[#94A3B8]">Refreshed</span>
            <span className="text-[#CBD5E1] tabular-nums">{refreshLabel}</span>
          </div>
          <div className="flex items-center justify-between pt-1 border-t border-[#1C2840]">
            <span className="text-[#64748B]">Version</span>
            <span className="text-[#94A3B8] tabular-nums">v{meta?.version || '2.0.0'}</span>
          </div>
        </div>
      ) : (
        <div className="py-3 border-t border-[#1F2C47] flex justify-center bg-[#0D1425]">
          <span
            title={isConnected ? 'Backend API Live' : 'Backend API Offline'}
            className={`w-2.5 h-2.5 rounded-full ${isConnected ? 'bg-[#22C55E]' : 'bg-[#EF4444]'}`}
          />
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop persistent sidebar */}
      <aside
        className={`hidden lg:block shrink-0 transition-[width] duration-200 h-screen sticky top-0 z-30 ${
          collapsed ? 'w-[70px]' : 'w-[250px]'
        }`}
      >
        {navContent}
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative w-[260px] max-w-[85vw] h-full z-10">{navContent}</div>
        </div>
      )}
    </>
  );
}
