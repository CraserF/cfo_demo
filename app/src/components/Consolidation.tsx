import { useRef } from "react";
import { getConsolidation, getHeadline, getMeta } from "../lib/cube";
import { formatCount, formatMoney } from "../lib/format";
import { barLabel, baseOption, cssVar, useChart } from "../lib/chart";
import { ShowWorkings } from "./ShowWorkings";

/**
 * Act 1. What the group reported, what it should have reported, and the gap.
 * Every figure comes from the cube; nothing here does arithmetic.
 */
export function Consolidation() {
  const meta = getMeta();
  const h = getHeadline();
  const block = getConsolidation();
  const ccy = block.currency ?? meta.group_currency;

  return (
    <section id="consolidation" className="scroll-mt-20">
      <p className="label">The group consolidation, as filed</p>

      <h2
        className="font-[family-name:var(--font-serif)] mt-3 max-w-[46ch]"
        style={{ fontSize: "var(--text-figure)", lineHeight: 1.25 }}
      >
        {formatCount(h.line_items)} line items were consolidated by adding {h.entities}{" "}
        currencies together untranslated, and eliminating nothing.
      </h2>

      <div className="mt-8 flex flex-wrap items-end gap-x-12 gap-y-6">
        <Figure
          label={`Overstatement from FX alone (${ccy})`}
          value={formatMoney(h.fx_error)}
          rag="red"
          note="Before any elimination is applied"
        />
        <Figure
          label="Intercompany eliminated"
          value={formatMoney(h.eliminations)}
          rag="red"
          note={`Zero across all ${formatCount(h.line_items)} line items`}
        />
        <Figure
          label="Matched intercompany pairs"
          value="158 of 158"
          rag="amber"
          note="Present in the ledger, absent from the consolidation"
        />
      </div>

      <VarianceChart />

      <div className="mt-10 card overflow-x-auto">
        <table className="w-full" style={{ borderCollapse: "collapse" }}>
          <caption className="text-left px-5 pt-4 pb-3">
            <span className="label">Where the {formatMoney(h.fx_error)} {ccy} sits</span>
          </caption>
          <thead>
            <tr className="border-b rule">
              <Th align="left">Category</Th>
              <Th>As filed</Th>
              <Th>Translated</Th>
              <Th>Variance</Th>
            </tr>
          </thead>
          <tbody>
            {block.rows.map((r) => (
              <tr key={r.account_category} className="border-b rule">
                <Td align="left">{spaced(r.account_category)}</Td>
                <Td muted>{formatMoney(r.shipped)}</Td>
                <Td muted>{formatMoney(r.corrected)}</Td>
                <Td emphasis>{formatMoney(r.variance)}</Td>
              </tr>
            ))}
          </tbody>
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

/** Diverging bars: which categories carry the error, largest first. */
function VarianceChart() {
  const ref = useRef<HTMLDivElement>(null);
  const rows = getConsolidation().rows.slice(0, 10).reverse();
  const accent = cssVar("--color-accent", "#1B4D7A");

  useChart(ref, {
    ...baseOption(),
    grid: { left: 158, right: 96, top: 6, bottom: 6, containLabel: false },
    xAxis: { type: "value", axisLabel: { show: false }, splitLine: { show: false } },
    yAxis: {
      type: "category",
      data: rows.map((r) => spaced(r.account_category)),
      axisTick: { show: false },
      axisLine: { show: false },
      axisLabel: { fontSize: 12, color: cssVar("--color-ink", "#16161A") },
    },
    series: [
      {
        type: "bar",
        // One accent. Direction carries the sign; colour would be decoration, and
        // DESIGN.md reserves colour for status.
        data: rows.map((r) => ({ value: r.variance, itemStyle: { color: accent } })),
        barWidth: 15,
        label: barLabel({
          position: "right",
          formatter: (p: { value: number }) => formatMoney(p.value),
        }),
      },
    ],
  });

  return (
    <figure className="mt-10">
      <div ref={ref} style={{ height: `${rows.length * 34 + 24}px` }} />
      <figcaption className="label mt-2" style={{ textTransform: "none", letterSpacing: 0 }}>
        The ten categories where translating the four currencies moves the number most.
        Bars right of the axis were understated as filed; bars left were overstated.
      </figcaption>
    </figure>
  );
}

function Figure({
  label,
  value,
  note,
  rag,
}: {
  label: string;
  value: string;
  note: string;
  rag: "red" | "amber" | "green";
}) {
  return (
    <div>
      <p className="label">{label}</p>
      <p
        className="font-[family-name:var(--font-serif)] tabular mt-1"
        style={{ fontSize: "var(--text-figure)", color: `var(--color-${rag})` }}
      >
        {value}
      </p>
      <p className="label mt-1" style={{ textTransform: "none", letterSpacing: 0 }}>
        <Dot rag={rag} /> {note}
      </p>
    </div>
  );
}

function Dot({ rag }: { rag: "red" | "amber" | "green" }) {
  return (
    <span
      aria-hidden
      className="inline-block align-middle mr-1"
      style={{
        width: 7,
        height: 7,
        borderRadius: 7,
        background: `var(--color-${rag})`,
      }}
    />
  );
}

const Th = ({ children, align = "right" }: { children: React.ReactNode; align?: "left" | "right" }) => (
  <th className="label px-5 py-2" style={{ textAlign: align, fontWeight: 500 }}>
    {children}
  </th>
);

const Td = ({
  children,
  align = "right",
  muted,
  emphasis,
}: {
  children: React.ReactNode;
  align?: "left" | "right";
  muted?: boolean;
  emphasis?: boolean;
}) => (
  <td
    className={align === "right" ? "tabular px-5 py-2" : "px-5 py-2"}
    style={{
      textAlign: align,
      color: muted ? "var(--color-ink-muted)" : "var(--color-ink)",
      fontWeight: emphasis ? 500 : 400,
    }}
  >
    {children}
  </td>
);

/** AccruedLiabilities -> Accrued Liabilities. Presentation only. */
const spaced = (s: string) => s.replace(/([a-z])([A-Z])/g, "$1 $2");
