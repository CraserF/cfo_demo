import { useRef } from "react";
import { baseOption, cssVar, useChart } from "../lib/chart";
import { getBridge, getHeadline } from "../lib/cube";
import { formatMoney } from "../lib/format";
import { ShowWorkings } from "./ShowWorkings";

/**
 * Each entity's contribution in group currency, with the FX effect as its own bar.
 *
 * The FX bar is the point. Burying translation inside an entity total is exactly what the
 * shipped consolidation did, and what a CFO suspects finance of doing.
 */
export function Bridge() {
  const ref = useRef<HTMLDivElement>(null);
  const block = getBridge();
  const fxError = getHeadline().fx_error;

  const entities = block.rows;
  const ink = cssVar("--color-ink-muted", "#6B6B73");
  const accent = cssVar("--color-accent", "#1B4D7A");
  const strong = cssVar("--color-ink", "#16161A");

  const labels = [...entities.map((e) => e.entity_code), "FX translation", "Group"];
  const groupTotal = entities.reduce((a, e) => a + e.group_amount, 0);
  const values = [...entities.map((e) => e.group_amount), fxError, groupTotal];
  const colors = [...entities.map(() => ink), accent, strong];

  useChart(ref, {
    ...baseOption(),
    grid: { left: 8, right: 8, top: 8, bottom: 28, containLabel: true },
    xAxis: { type: "category", data: labels, axisTick: { show: false }, axisLine: { show: false } },
    yAxis: { type: "value", axisLabel: { show: false }, splitLine: { show: false } },
    series: [
      {
        type: "bar",
        data: values.map((v, i) => ({ value: v, itemStyle: { color: colors[i] } })),
        barWidth: 46,
        label: {
          show: true,
          position: "top",
          formatter: (p: { value: number }) => formatMoney(p.value),
        },
      },
    ],
  });

  return (
    <figure id="bridge" className="scroll-mt-20">
      <div ref={ref} style={{ height: "260px" }} />
      <figcaption className="label mt-2 flex items-start justify-between gap-6" style={{ textTransform: "none", letterSpacing: 0 }}>
        <span style={{ maxWidth: "70ch" }}>
          Entity contributions translated to {block.currency}. The FX bar is the amount the
          shipped consolidation lost by adding four currencies together untranslated — it
          belongs on the chart, not inside another bar.
        </span>
        <ShowWorkings traceId={block.trace_id} trigger="Show workings" />
      </figcaption>
    </figure>
  );
}
