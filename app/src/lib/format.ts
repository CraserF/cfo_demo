/**
 * One place for every number on the page — BUILD_SPEC §9.4. Formatting only: this
 * module never computes a figure, it only decides how an already-computed figure is
 * displayed. `cutoff` always comes from cube.meta.decimals_cutoff (config.DECIMALS_CUTOFF
 * on the Python side) rather than being retyped here.
 */
const EM_DASH = "—";

// The cutoff still comes from fincon.config via cube.meta — main.tsx sets it once at
// startup. It is injected rather than imported so this module has no dependencies and can
// be tested on its own; importing the cube here made the formatter untestable.
let cutoff = 10_000;

export function setDecimalsCutoff(value: number): void {
  cutoff = value;
}

function defaultCutoff(): number {
  return cutoff;
}

/** Thousands separators always; parentheses for negatives, not a minus sign — this is
 * a financial statement. `null` is `—`, never `0`, never blank (§9.4, §12). */
export function formatMoney(value: number | null | undefined, cutoff = defaultCutoff()): string {
  if (value === null || value === undefined || Number.isNaN(value)) return EM_DASH;
  const decimals = Math.abs(value) >= cutoff ? 0 : 2;
  const formatted = Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return value < 0 ? `(${formatted})` : formatted;
}

export function formatCurrency(
  value: number | null | undefined,
  currency: string,
  cutoff = defaultCutoff()
): string {
  const amount = formatMoney(value, cutoff);
  return amount === EM_DASH ? EM_DASH : `${amount} ${currency}`;
}

/** Plain integer counts — document counts, exception counts. Never a decimal. */
export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return EM_DASH;
  return Math.round(value).toLocaleString("en-US");
}

/** One decimal, always signed for deltas (§9.4). Pass signed=false for a plain share. */
export function formatPercent(
  value: number | null | undefined,
  opts: { signed?: boolean } = {}
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return EM_DASH;
  const signed = opts.signed ?? true;
  const pct = value * 100;
  const sign = signed && pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(1)}%`;
}

export function formatNull(value: unknown): string {
  return value === null || value === undefined || value === "" ? EM_DASH : String(value);
}
