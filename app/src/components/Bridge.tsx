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
          <p className="label">Where the error comes from</p>
          <h2
            className="font-[family-name:var(--font-serif)] mt-3 max-w-[46ch]"
            style={{ fontSize: "var(--text-figure)", lineHeight: 1.25 }}
          >
            {spaced(category)}, entity by entity.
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

  // Four of these categories are credit balances, so their figures are negative and the
  // bars would hang below the axis — a waterfall reading downwards is a waterfall nobody
  // reads. Everything is normalised to magnitude so every category rises from the same
  // base. The arithmetic is linear, so the bridge still reconciles exactly; the caption
  // says which way round it is.
  const sign = filed < 0 ? -1 : 1;
  const isCredit = sign === -1;

  const ink = cssVar("--color-ink", "#16161A");
  const muted = cssVar("--color-ink-subtle", "#9C9CA4");
  const accent = cssVar("--color-accent", "#1B4D7A");

  // Floating steps: a transparent base bar carries each step up to where it starts.
  const labels = ["As filed", ...rows.map((r) => `${r.entity_code} · ${ENTITY_CCY[r.entity_code]}`), "Translated"];
  const base: number[] = [0];
  const span: (number | null)[] = [filed];
  const colors: string[] = [ink];

  let running = filed;
  for (const r of rows) {
    const lo = Math.min(running, running + r.fx_effect);
    base.push(lo);
    span.push(Math.abs(r.fx_effect));
    // Accent for every real step. The bar's own direction shows which way it moved;
    // colouring by sign would be decoration, which DESIGN.md does not allow.
    colors.push(r.fx_effect === 0 ? muted : accent);
    running += r.fx_effect;
  }
  base.push(0);
  span.push(translated);
  colors.push(ink);

  const stepValues = [filed, ...rows.map((r) => r.fx_effect), translated];

  useChart(ref, {
    ...baseOption(),
    grid: { left: 8, right: 8, top: 36, bottom: 34, containLabel: true },
    xAxis: {
      type: "category",
      data: labels,
      axisTick: { show: false },
      // The base line. Every bar starts here, which is the whole point of the chart.
      axisLine: { show: true, lineStyle: { color: cssVar("--color-ink", "#16161A"), width: 1 } },
      axisLabel: { color: cssVar("--color-ink-muted", "#6B6B73"), fontSize: 11 },  // --text-micro
    },
    yAxis: {
      type: "value",
      min: 0,
      axisLabel: { show: false },
      splitLine: { lineStyle: { color: cssVar("--color-rule", "#E6E3DE") } },
    },
    series: [
      { type: "bar", stack: "w", itemStyle: { color: "transparent" }, data: base, silent: true },
      {
        type: "bar",
        stack: "w",
        barWidth: 52,
        data: span.map((v, i) => ({ value: v, itemStyle: { color: colors[i] } })),
        label: barLabel({
          position: "top",
          formatter: (p: { dataIndex: number }) => formatMoney(stepValues[p.dataIndex]),
          color: cssVar("--color-ink", "#16161A"),
        }),
      },
    ],
  });

  return (
    <figure className="mt-8">
      <div ref={ref} style={{ height: "300px" }} />
      <figcaption
        className="note mt-2"
      >
        As filed {formatMoney(filed)} {currency}, plus each entity's translation effect,
        gives {formatMoney(translated)} {currency}. The parent reports in USD, so its effect
        is nil — every bar in between is an entity whose currency was never converted.
        {isCredit
          ? " This is a credit balance: bar heights show magnitude, and the figures beneath them keep their real sign."
          : ""}
      </figcaption>
    </figure>
  );
}

const spaced = (s: string) => s.replace(/([a-z])([A-Z])/g, "$1 $2");
