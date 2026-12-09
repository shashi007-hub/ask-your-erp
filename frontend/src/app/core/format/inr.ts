const LOCALE: Record<string, string> = { INR: 'en-IN', EUR: 'en-IE' };

/** ₹ amounts: LLM calls cost fractions of a paisa, so small amounts keep more decimals. */
export function formatInr(value: number, estimated = false): string {
  return formatMoney(value, 'INR', estimated);
}

/** Any currency, same decimal rule as formatInr. `≈` marks amounts priced from estimated tokens. */
export function formatMoney(value: number, currency: string, estimated = false): string {
  const abs = Math.abs(value);
  const digits = abs === 0 ? 2 : abs < 0.01 ? 6 : abs < 1 ? 4 : 2;
  const text = new Intl.NumberFormat(LOCALE[currency] ?? 'en-IN', {
    style: 'currency',
    currency,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
  return estimated ? `≈ ${text}` : text;
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('en-IN').format(value);
}

/** YYYY-MM-DD in UTC, matching the backend's day boundaries. */
export function isoDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}
