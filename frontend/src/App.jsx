import { useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { FilterProvider } from './context/FilterContext';
import { ThemeProvider } from './context/ThemeContext';
import { DashboardCustomizationProvider } from './context/DashboardCustomizationContext';
import CustomizeDashboardDrawer from './components/CustomizeDashboardDrawer';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';

import OverviewPage from './pages/OverviewPage';
import BusinessPerformancePage from './pages/BusinessPerformancePage';
import UnitEconomicsPage from './pages/UnitEconomicsPage';
import ExperimentAnalysisPage from './pages/ExperimentAnalysisPage';
import CustomerInsightsPage from './pages/CustomerInsightsPage';
import DataQualityPage from './pages/DataQualityPage';
import DemandForecastPage from './pages/DemandForecastPage';
import AskDataPage from './pages/AskDataPage';

export default function App() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <ThemeProvider>
      <DashboardCustomizationProvider>
        <BrowserRouter>
          <FilterProvider>
            <div className="min-h-screen flex bg-[var(--bg-main)] text-[var(--text-main)] transition-colors">
          <Sidebar
            collapsed={sidebarCollapsed}
            setCollapsed={setSidebarCollapsed}
            mobileOpen={mobileMenuOpen}
            setMobileOpen={setMobileMenuOpen}
          />
          <div className="flex-1 min-w-0 flex flex-col">
            <TopBar onOpenMobileMenu={() => setMobileMenuOpen(true)} />
            <main className="flex-1 px-4 sm:px-6 py-6 max-w-[1600px] w-full mx-auto">
              <Routes>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/performance" element={<BusinessPerformancePage />} />
                <Route path="/unit-economics" element={<UnitEconomicsPage />} />
                <Route path="/experiment" element={<ExperimentAnalysisPage />} />
                <Route path="/customers" element={<CustomerInsightsPage />} />
                <Route path="/data-quality" element={<DataQualityPage />} />
                <Route path="/forecast" element={<DemandForecastPage />} />
                <Route path="/ask" element={<AskDataPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </main>
          </div>
          <CustomizeDashboardDrawer />
        </div>
        </FilterProvider>
      </BrowserRouter>
      </DashboardCustomizationProvider>
    </ThemeProvider>
  );
}
