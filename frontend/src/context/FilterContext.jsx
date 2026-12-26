import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../services/api';

const DEFAULT_FILTERS = {
  city: 'All',
  start_date: '',
  end_date: '',
  week: '',
  time_band: 'All',
  hour_band: 'all',
  experiment_group: 'All',
};

const FilterContext = createContext(null);

export function FilterProvider({ children }) {
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [meta, setMeta] = useState(null);
  const [metaError, setMetaError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    let active = true;
    api
      .getMeta()
      .then((d) => {
        if (active) {
          setMeta(d);
          setMetaError(null);
        }
      })
      .catch((err) => {
        if (active) setMetaError(err.message);
      });
    return () => {
      active = false;
    };
  }, []);

  const updateFilter = useCallback((key, value) => {
    setFilters((prev) => {
      const next = { ...prev, [key]: value };
      // Keep week and explicit date range mutually coherent
      if (key === 'week' && value !== '') {
        next.start_date = '';
        next.end_date = '';
      }
      if ((key === 'start_date' || key === 'end_date') && value !== '') {
        next.week = '';
      }
      return next;
    });
  }, []);

  const resetFilters = useCallback(() => {
    setFilters(DEFAULT_FILTERS);
    setSearchQuery('');
  }, []);

  const activeFilterCount = useMemo(
    () =>
      Object.entries(filters).filter(
        ([k, v]) => v !== '' && v !== DEFAULT_FILTERS[k]
      ).length,
    [filters]
  );

  const value = useMemo(
    () => ({
      filters,
      updateFilter,
      resetFilters,
      activeFilterCount,
      meta,
      metaError,
      searchQuery,
      setSearchQuery,
    }),
    [filters, updateFilter, resetFilters, activeFilterCount, meta, metaError, searchQuery]
  );

  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}

export function useFilters() {
  const ctx = useContext(FilterContext);
  if (!ctx) throw new Error('useFilters must be used inside FilterProvider');
  return ctx;
}
