import { useId, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Search } from 'lucide-react';

/**
 * Accessible, sortable, searchable, paginated data table with sticky header
 * and theme-aware row/cell highlights.
 */
export default function DataTable({
  caption,
  columns,
  rows,
  emptyText = 'No records available.',
  searchable,
  pageSize = 10,
}) {
  const captionId = useId();
  const [sortConfig, setSortConfig] = useState({ key: null, direction: 'asc' });
  const [filterText, setFilterText] = useState('');
  const [page, setPage] = useState(1);

  const showSearch = searchable ?? (rows && rows.length > 6);

  const filteredRows = useMemo(() => {
    if (!rows) return [];
    const q = filterText.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((row) =>
      columns.some((col) => {
        const val = row[col.key];
        return val !== null && val !== undefined && String(val).toLowerCase().includes(q);
      })
    );
  }, [rows, columns, filterText]);

  const sortedRows = useMemo(() => {
    if (!sortConfig.key) return filteredRows;
    const { key, direction } = sortConfig;
    const mult = direction === 'asc' ? 1 : -1;
    return [...filteredRows].sort((a, b) => {
      const av = a[key];
      const bv = b[key];
      if (av === null || av === undefined) return 1;
      if (bv === null || bv === undefined) return -1;
      if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * mult;
      return String(av).localeCompare(String(bv), undefined, { numeric: true }) * mult;
    });
  }, [filteredRows, sortConfig]);

  const totalPages = Math.max(1, Math.ceil(sortedRows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedRows = useMemo(() => {
    if (sortedRows.length <= pageSize) return sortedRows;
    const start = (safePage - 1) * pageSize;
    return sortedRows.slice(start, start + pageSize);
  }, [sortedRows, safePage, pageSize]);

  if (!rows || rows.length === 0) {
    return <p className="text-xs text-[var(--text-muted)] py-4">{emptyText}</p>;
  }

  const toggleSort = (key) => {
    setPage(1);
    setSortConfig((prev) => {
      if (prev.key !== key) return { key, direction: 'desc' };
      if (prev.direction === 'desc') return { key, direction: 'asc' };
      return { key: null, direction: 'asc' };
    });
  };

  return (
    <div className="space-y-2.5">
      {showSearch && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="relative w-full sm:w-60">
            <Search className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={filterText}
              onChange={(e) => {
                setFilterText(e.target.value);
                setPage(1);
              }}
              placeholder="Filter rows..."
              className="w-full bg-[var(--bg-inset)] border border-[var(--border-subtle)] rounded-lg pl-8 pr-3 py-1.5 text-xs text-[var(--text-main)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[var(--accent-primary)]"
            />
          </div>
          <span className="text-[11px] text-[var(--text-muted)] tabular-nums">
            {sortedRows.length} {sortedRows.length === 1 ? 'row' : 'rows'}
          </span>
        </div>
      )}

      <div
        className="table-scroll rounded-lg border border-[var(--border-subtle)]"
        role="region"
        aria-labelledby={caption ? captionId : undefined}
        tabIndex={0}
      >
        <table className="text-left text-xs sm:text-[13px]">
          {caption && (
            <caption id={captionId} className="sr-only">
              {caption}
            </caption>
          )}
          <thead>
            <tr>
              {columns.map((col) => {
                const isSorted = sortConfig.key === col.key;
                return (
                  <th
                    key={col.key}
                    scope="col"
                    className={`px-3.5 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] border-b border-[var(--border-subtle)] whitespace-nowrap ${
                      col.align === 'right' ? 'text-right' : col.align === 'center' ? 'text-center' : 'text-left'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort(col.key)}
                      className={`inline-flex items-center gap-1 hover:text-[var(--text-main)] transition-colors ${
                        col.align === 'right' ? 'flex-row-reverse' : ''
                      }`}
                    >
                      <span>{col.label}</span>
                      {isSorted ? (
                        sortConfig.direction === 'asc' ? (
                          <ArrowUp className="w-3 h-3 text-[var(--accent-primary)]" />
                        ) : (
                          <ArrowDown className="w-3 h-3 text-[var(--accent-primary)]" />
                        )
                      ) : (
                        <ArrowUpDown className="w-3 h-3 opacity-35" />
                      )}
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {pagedRows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-3.5 py-6 text-center text-xs text-[var(--text-muted)]">
                  No matching rows.
                </td>
              </tr>
            ) : (
              pagedRows.map((row, rIdx) => (
                <tr key={rIdx} className="hover:bg-[var(--bg-table-hover)] transition-colors">
                  {columns.map((col, cIdx) => {
                    const raw = row[col.key];
                    const content = col.render ? col.render(raw, row) : raw ?? '—';
                    if (cIdx === 0 && col.isRowHeader) {
                      return (
                        <th
                          key={col.key}
                          scope="row"
                          className="px-3.5 py-2.5 font-medium text-[var(--text-main)] whitespace-nowrap"
                        >
                          {content}
                        </th>
                      );
                    }
                    return (
                      <td
                        key={col.key}
                        className={`px-3.5 py-2.5 text-[var(--text-secondary)] whitespace-nowrap ${
                          col.align === 'right'
                            ? 'text-right tabular-nums'
                            : col.align === 'center'
                            ? 'text-center'
                            : 'text-left'
                        }`}
                      >
                        {content}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {sortedRows.length > pageSize && (
        <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)] pt-0.5">
          <span className="tabular-nums">
            Page {safePage} of {totalPages}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="p-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-inset)] disabled:opacity-40 hover:border-[var(--border-strong)]"
              aria-label="Previous page"
            >
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="p-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-inset)] disabled:opacity-40 hover:border-[var(--border-strong)]"
              aria-label="Next page"
            >
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
