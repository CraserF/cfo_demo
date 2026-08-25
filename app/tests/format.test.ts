/**
 * The formatting rules from DESIGN.md, asserted at the boundary.
 *
 * Run with `make test` (it shells out to node --experimental-strip-types). formatMoney's
 * cutoff is passed explicitly here so the test does not need a cube to exist.
 */
import { formatMoney, formatPercent, formatCount, formatNull } from "../src/lib/format.ts";

const CUTOFF = 10_000;
let failures = 0;

function eq(name: string, got: unknown, want: unknown) {
  const ok = got === want;
  if (!ok) failures++;
  console.log(`${ok ? "ok  " : "FAIL"} ${name}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`);
}

// Above the cutoff: thousands, no decimals. Below: whole units to 2dp.
eq("at the cutoff, no decimals", formatMoney(10_000, CUTOFF), "10,000");
eq("just below the cutoff, 2dp", formatMoney(9_999.5, CUTOFF), "9,999.50");
eq("well above the cutoff", formatMoney(609_304_767.84, CUTOFF), "609,304,768");
eq("small value keeps decimals", formatMoney(12.5, CUTOFF), "12.50");

// Negatives are parenthesised, not signed — this is a financial statement.
eq("negative above cutoff", formatMoney(-4_299_648_254, CUTOFF), "(4,299,648,254)");
eq("negative below cutoff", formatMoney(-12.5, CUTOFF), "(12.50)");
eq("negative zero is not parenthesised", formatMoney(-0, CUTOFF), "0.00");

// Null is an em dash. Never 0, never blank.
eq("null", formatMoney(null, CUTOFF), "—");
eq("undefined", formatMoney(undefined, CUTOFF), "—");
eq("NaN", formatMoney(NaN, CUTOFF), "—");
eq("zero is a real zero", formatMoney(0, CUTOFF), "0.00");

eq("count", formatCount(174_944), "174,944");
eq("count null", formatCount(null), "—");
eq("null helper", formatNull(null), "—");
eq("percent signed", formatPercent(0.037), "+3.7%");
eq("percent negative", formatPercent(-0.037), "-3.7%");

console.log(failures ? `\nFAILED: ${failures} assertion(s)` : "\nall checks passed");
process.exit(failures ? 1 : 0);
