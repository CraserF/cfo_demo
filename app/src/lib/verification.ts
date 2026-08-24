/**
 * Reads what the CLI wrote. This module never decides anything — status, detail and
 * evidence all come from out/verification.ndjson exactly as `cli verify` produced them.
 */

export type Status = "pass" | "fail" | "empty" | "info";

export interface Check {
  id: string;
  group: string;
  label: string;
  status: Status;
  detail: string;
  evidence: string;
  ms: number;
}

export interface PlannedCheck {
  id: string;
  group: string;
  label: string;
}

export async function fetchPlan(): Promise<{ plan: PlannedCheck[]; stagger_ms: number }> {
  const res = await fetch("/api/verification-plan");
  const body = await res.json();
  return { plan: body.plan ?? [], stagger_ms: body.stagger_ms ?? 400 };
}

export async function fetchChecks(): Promise<Check[]> {
  const res = await fetch("/api/verification");
  const text = await res.text();
  return text
    .split("\n")
    .filter((line) => line.trim().length > 0)
    .map((line) => JSON.parse(line) as Check);
}

export async function startVerification(): Promise<void> {
  await fetch("/api/verify", { method: "POST" });
}

export const STATUS_LABEL: Record<Status, string> = {
  pass: "Pass",
  fail: "Fail",
  empty: "Empty",
  info: "Info",
};

/** Colour is never the only signal — every dot pairs with the text label above. */
export const STATUS_COLOR: Record<Status, { fg: string; bg: string }> = {
  pass: { fg: "var(--color-green)", bg: "var(--color-green-bg)" },
  fail: { fg: "var(--color-red)", bg: "var(--color-red-bg)" },
  empty: { fg: "var(--color-ink-subtle)", bg: "var(--color-sunken)" },
  info: { fg: "var(--color-accent)", bg: "var(--color-accent-weak)" },
};
