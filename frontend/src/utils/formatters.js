/** Formatters & CSV export helpers for ZIPPTO NIGHT OWL. */

export function formatINR(value, { compact = false, decimals = 0 } = {}) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const num = Number(value);
  const sign = num < 0 ? '-' : '';
  const abs = Math.abs(num);

  if (compact) {
    if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} Cr`;
    if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} L`;
    if (abs >= 1e3) return `${sign}₹${(abs / 1e3).toFixed(1)}K`;
  }
  return `${sign}₹${abs.toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

export function formatNumber(value, decimals = 0) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return Number(value).toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatPct(value, decimals = 2, showSign = false) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const num = Number(value);
  const sign = showSign && num > 0 ? '+' : '';
  return `${sign}${num.toFixed(decimals)}%`;
}

export function formatPValue(p) {
  if (p === null || p === undefined || Number.isNaN(Number(p))) return '—';
  const num = Number(p);
  if (num < 0.0001) return '<0.0001';
  return num.toFixed(4);
}

const EXCLUDED_CSV_PII_FIELDS = new Set([
  'email',
  'email_address',
  'phone',
  'phone_number',
  'mobile',
  'mobile_number',
  'contact_number',
  'full_name',
  'first_name',
  'last_name',
  'customer_name',
  'rider_name',
  'address',
  'home_address',
  'delivery_address',
  'ssn',
  'aadhaar',
  'aadhaar_number',
  'pan',
  'pan_number',
  'ip_address',
  'credit_card',
  'card_number',
  'bank_account',
  'password',
  'password_hash',
  'customer_id',
  'rider_id',
  'user_id',
  'device_id',
]);

function neutralizeFormulaCell(val) {
  if (val === null || val === undefined) return '';
  if (typeof val === 'number' || typeof val === 'boolean') return String(val);
  const str = String(val);
  return /^[=+\-@\t\r]/.test(str) ? `'${str}` : str;
}

export function exportRowsToCSV(filename, rows) {
  if (!rows || rows.length === 0) return;
  const headers = Object.keys(rows[0]).filter(
    (h) => !EXCLUDED_CSV_PII_FIELDS.has(h.trim().toLowerCase())
  );
  if (headers.length === 0) return;

  const escape = (val) => {
    const safe = neutralizeFormulaCell(val);
    return /[",\n\r]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
  };
  const csv = [
    headers.map(escape).join(','),
    ...rows.map((r) => headers.map((h) => escape(r[h])).join(',')),
  ].join('\n');

  const safeName = String(filename || 'export.csv').replace(/[^a-zA-Z0-9._-]/g, '_');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = safeName.endsWith('.csv') ? safeName : `${safeName}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
