import { useState } from "react";
import { ENTITY_CURRENCY, getStatement, type StatementRow } from "../lib/cube";
import { formatMoney } from "../lib/format";
import { ShowWorkings } from "./ShowWorkings";

const ENTITIES = ["e1000", "e2000", "e2100", "e3000"] as const;
const KINDS = [
  { id: "balance_sheet", label: "Balance sheet" },
  { id: "income_statement", label: "Income statement" },
] as const;

/**
 * What each entity reported, as it reported it. Sections, ordering, indents and subtotal
 * flags come from the source — this is the entity's own presentation, not one we invented.
 *
 * Columns are deliberately NOT totalled: each is in a different functional currency, and
 * adding them is exactly the mistake Act 1 is about.
 */
export function Statements() {
  const [kind, setKind] = useState<(typeof KINDS)[number]["id"]>("balance_sheet");
  const block = getStatement(kind);

  return (
    <section id="statements" className="scroll-mt-20">
      <div className="flex items-baseline justify-between gap-6 flex-wrap">
        <div>
          <p className="label">As each entity reported it</p>
          <h2
            className="font-[family-name:var(--font-serif)] mt-3 max-w-[46ch]"
            style={{ fontSize: "var(--text-figure)", lineHeight: 1.25 }}
          >
            Four sets of books, four currencies, period 12.
          </h2>
        </div>
        <div className="flex gap-1 shrink-0">
          {KINDS.map((k) => (
            <button
              key={k.id}
              onClick={() => setKind(k.id)}
              aria-pressed={kind === k.id}
              className="label px-3 py-1.5 border rule"
              style={{
                borderRadius: "var(--radius-card)",
                background: kind === k.id ? "var(--color-accent-weak)" : "var(--color-surface)",
                color: kind === k.id ? "var(--color-accent)" : "var(--color-ink-muted)",
                cursor: "pointer",
              }}
            >
              {k.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-8 card overflow-x-auto">
        <table className="w-full" style={{ borderCollapse: "collapse" }}>
          <thead>
            <tr className="border-b rule">
              <th className="label px-5 py-2 text-left" style={{ fontWeight: 500 }}>
                {KINDS.find((k) => k.id === kind)?.label}
              </th>
              {ENTITIES.map((e) => (
                <th key={e} className="label px-5 py-2 text-right" style={{ fontWeight: 500 }}>
                  {e.slice(1)}
                  <span className="block" style={{ color: "var(--color-ink-subtle)" }}>
                    {ENTITY_CURRENCY[e]}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{rowsWithSections(block.rows)}</tbody>
        </table>
        <div className="px-5 py-4 flex items-start justify-between gap-6">
          <ul className="label" style={{ textTransform: "none", letterSpacing: 0, maxWidth: "70ch" }}>
            {(block.caveats ?? []).map((c) => (
              <li key={c} className="mb-1">{c}</li>
            ))}
          </ul>
          <ShowWorkings traceId={block.trace_id} trigger="Show workings" />
        </div>
      </div>
    </section>
  );
}

/** Emits a section heading whenever the source's section changes. */
function rowsWithSections(rows: StatementRow[]) {
  const out: React.ReactNode[] = [];
  let section: string | null = null;
  for (const r of rows) {
    if (r.section && r.section !== section) {
      section = r.section;
      out.push(
        <tr key={`s-${section}`}>
          <td colSpan={5} className="label px-5 pt-5 pb-1" style={{ color: "var(--color-ink)" }}>
            {section}
          </td>
        </tr>,
      );
    }
    out.push(
      <tr key={r.line_code} className={r.is_total ? "border-t rule" : ""}>
        <td
          className="px-5 py-1.5"
          style={{
            paddingLeft: `${1.25 + r.indent_level * 0.9}rem`,
            fontWeight: r.is_total ? 500 : 400,
          }}
        >
          {r.label}
        </td>
        {ENTITIES.map((e) => (
          <td
            key={e}
            className="tabular px-5 py-1.5 text-right"
            style={{
              fontWeight: r.is_total ? 500 : 400,
              color: r.is_total ? "var(--color-ink)" : "var(--color-ink-muted)",
            }}
          >
            {r[e] === null || r[e] === undefined ? "—" : formatMoney(r[e] as number)}
          </td>
        ))}
      </tr>,
    );
  }
  return out;
}
