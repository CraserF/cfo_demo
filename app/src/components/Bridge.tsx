import { useMemo, useRef, useState } from "react";
import { barLabel, baseOption, cssVar, useChart } from "../lib/chart";
import { getBridge } from "../lib/cube";
import { formatMoney } from "../lib/format";
import { ShowWorkings } from "./ShowWorkings";

const ENTITY_CCY: Record<string, string> = {
  "1000": "USD", "2000": "EUR", "2100": "GBP", "3000": "SGD",
};

/**
 * Where the error comes from, one category at a time.
 *
 * As filed + each entity's translation effect = translated. It reconciles exactly, which
 * the previous version did not: it summed all eighteen categories together, adding balance
 * sheet to income statement to reach a total that tied to nothing.
 */
export function Bridge() {
  const block = getBridge();

  const categories = useMemo(() => {
    const seen: string[] = [];
    for (const r of block.rows) if (!seen.includes(r.account_category)) seen.push(r.account_category);
    return seen.slice(0, 6);
  }, [block.rows]);

  const [category, setCategory] = useState(categories[0]);
  const rows = block.rows.filter((r) => r.account_category === category);

  return (
    <section id="bridge" className="scroll-mt-20">
      <div className="flex items-baseline justify-between gap-6 flex-wrap">
        <div>
          <p className="label">Which company the error comes from</p>
          <h2
            className="font-[family-name:var(--font-serif)] mt-3 max-w-[46ch]"
            style={{ fontSize: "var(--text-figure)", lineHeight: 1.25 }}
          >
            {spaced(category)}, company by company.
          </h2>
        </div>
        <div className="flex flex-wrap gap-1 shrink-0">
          {categories.map((c) => (
            <button
              key={c}
              onClick={() => setCategory(c)}
              aria-pressed={c === category}
              className="label px-3 py-1.5 border rule"
              style={{
                borderRadius: "var(--radius-card)",
                background: c === category ? "var(--color-accent-weak)" : "var(--color-surface)",
                color: c === category ? "var(--color-accent)" : "var(--color-ink-muted)",
                cursor: "pointer",
              }}
            >
              {spaced(c)}
            </button>
          ))}
        </div>
      </div>

      <Waterfall rows={rows} currency={block.currency ?? "USD"} />

      <div className="mt-4 flex items-start justify-between gap-6">
        <ul className="note">
          {(block.caveats ?? []).map((c) => (
            <li key={c} className="mb-1">{c}</li>
          ))}
        </ul>
        <ShowWorkings traceId={block.trace_id} trigger="Show workings" />
      </div>
    </section>
  );
}

function Waterfall({ rows, currency }: { rows: ReturnType<typeof getBridge>["rows"]; currency: string }) {
  const ref = useRef<HTMLDivElement>(null);

  const filed = rows.reduce((a, r) => a + r.as_filed, 0);
  const translated = rows.reduce((a, r) => a + r.translated, 0);
  const net = translated - filed;

  const accent = cssVar("--color-accent", "#1B4D7A");
  const muted = cssVar("--color-ink-subtle", "#8B8B93");

  // Not a waterfall. The translation effects are 11-19% of the totals, so floating them on
  // top of a full-height total bar rendered them as slivers hanging near the top of the
  // chart with nothing under them. They are now drawn on their own scale, every bar
  // grounded on the base line, and the two totals are stated as figures above instead.
  const effects = rows.map((r) => r.fx_effect);

  useChart(ref, {
    ...baseOption(),
    grid: { left: 8, right: 8, top: 34, bottom: 34, containLabel: true },
    xAxis: {
      type: "category",
      data: rows.map((r) => `${r.entity_code} · ${ENTITY_CCY[r.entity_code]}`),
      axisTick: { show: false },
      axisLine: { show: true, lineStyle: { color: cssVar("--color-ink", "#16161A"), width: 1 } },
      axisLabel: { color: cssVar("--color-ink-muted", "#6B6B73"), fontSize: 11 },
    },
    yAxis: {
      type: "value",
      min: 0,
      axisLabel: { show: false },
      splitLine: { lineStyle: { color: cssVar("--color-rule", "#E6E3DE") } },
    },
    series: [
      {
        type: "bar",
        barWidth: 52,
        // Height is magnitude so every bar rises from the base; the label carries the sign.
        data: effects.map((v) => ({
          value: Math.abs(v),
          itemStyle: { color: v === 0 ? muted : accent },
        })),
        label: barLabel({
          position: "top",
          color: cssVar("--color-ink", "#16161A"),
          formatter: (p: { dataIndex: number }) => {
            const v = effects[p.dataIndex];
            if (v === 0) return "nil";
            return `${v > 0 ? "▲" : "▼"} ${formatMoney(Math.abs(v))}`;
          },
        }),
      },
    ],
  });

  return (
    <figure className="mt-8">
      <div className="flex flex-wrap items-baseline gap-x-10 gap-y-3">
        <Total label="As filed" value={filed} currency={currency} />
        <span aria-hidden style={{ color: "var(--color-ink-subtle)" }}>→</span>
        <Total label="Translated" value={translated} currency={currency} />
        <div>
          <p className="label">Difference converting makes</p>
          <p
            className="font-[family-name:var(--font-serif)] tabular mt-1"
            style={{ fontSize: "var(--text-title)", color: "var(--color-accent)" }}
          >
            {net > 0 ? "▲" : "▼"} {formatMoney(Math.abs(net))}
          </p>
        </div>
      </div>

      <div ref={ref} style={{ height: "260px" }} className="mt-6" />

      <figcaption className="note mt-2">
        One bar per entity: how much that company's figures move when its own currency is
        actually converted. Bar height is the size of the move and the label shows its
        direction; the parent reports in {currency}, so its effect is nil. The four together
        are the difference between the two figures above.
      </figcaption>
    </figure>
  );
}

function Total({ label, value, currency }: { label: string; value: number; currency: string }) {
  return (
    <div>
      <p className="label">{label}</p>
      <p
        className="font-[family-name:var(--font-serif)] tabular mt-1"
        style={{ fontSize: "var(--text-title)" }}
      >
        {formatMoney(value)}{" "}
        <span className="label" style={{ fontSize: "var(--text-micro)" }}>{currency}</span>
      </p>
    </div>
  );
}

const spaced = (s: string) => s.replace(/([a-z])([A-Z])/g, "$1 $2");
