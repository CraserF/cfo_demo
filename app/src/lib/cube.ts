/**
 * Typed accessors over cube.json — the only interface between Python and the browser.
 * This module reads. It never sums, divides or derives a percentage: anything that looks
 * like arithmetic on a cube value belongs in SQL, not here.
 */
import rawCube from "../data/cube.json";

export interface Meta {
  commit: string;
  fiscal_scope: string;
  group_currency: string;
  rate_basis: string;
  decimals_cutoff: number;
  verify_stagger_ms: number;
  source_rows: number;
}

export interface Block<Row> {
  rows: Row[];
  trace_id: string;
  currency?: string;
  caveats?: string[];
}

export interface HeadlineRow {
  line_items: number;
  entities: number;
  categories: number;
  eliminations: number;
  fx_error: number;
}

export interface ConsolidationRow {
  account_category: string;
  shipped: number;
  corrected: number;
  variance: number;
  eliminations: number;
}

export interface BridgeRow {
  account_category: string;
  entity_code: string;
  as_filed: number;
  fx_effect: number;
  translated: number;
}

export interface StatementRow {
  line_code: string;
  label: string;
  section: string;
  sort_order: number;
  indent_level: number;
  is_total: boolean;
  e1000: number | null;
  e2000: number | null;
  e2100: number | null;
  e3000: number | null;
}

export interface Finding {
  id: string;
  title: string;
  severity: "high" | "medium" | "low";
  explanation: string;
  measure: string;
  rule: string;
  exception_count: number;
  value_at_risk: number;
  currency: string;
  columns: string[];
  population: number;
  observed_max: number | null;
  observed_max_label: string | null;
  sample: Record<string, unknown>[];
  trace_id: string;
  insufficient_data: boolean;
}

export type VerificationStatus = "pass" | "fail" | "empty" | "info";

export interface VerificationRow {
  id: string;
  group: string;
  label: string;
  status: VerificationStatus;
  detail: string;
  evidence: string;
  ms: number;
}

export interface Receipt {
  sql: string;
  duration_ms: number | null;
  row_count: number | null;
  caller: string;
}

interface Cube {
  meta: Meta;
  headline: Block<HeadlineRow>;
  consolidation: Block<ConsolidationRow>;
  bridge: Block<BridgeRow>;
  balance_sheet: Block<StatementRow>;
  income_statement: Block<StatementRow>;
  findings: Finding[];
  verification: VerificationRow[];
  receipts: Record<string, Receipt>;
}

export const cube = rawCube as unknown as Cube;

export const getMeta = (): Meta => cube.meta;
export const getHeadline = (): HeadlineRow => cube.headline.rows[0];
export const getConsolidation = (): Block<ConsolidationRow> => cube.consolidation;
export const getBridge = (): Block<BridgeRow> => cube.bridge;
export const getStatement = (kind: "balance_sheet" | "income_statement"): Block<StatementRow> =>
  cube[kind];
export const getFindings = (): Finding[] => cube.findings;
export const getVerification = (): VerificationRow[] => cube.verification;
export const getReceipt = (traceId: string): Receipt | undefined => cube.receipts[traceId];

/** Entity code -> the currency it reports in. Labelling is never optional. */
export const ENTITY_CURRENCY: Record<string, string> = {
  e1000: "USD",
  e2000: "EUR",
  e2100: "GBP",
  e3000: "SGD",
};
