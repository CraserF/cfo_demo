/**
 * The one ECharts theme. BUILD_SPEC §10.1 — every chart in the app composes from
 * baseOption(); a chart that sets its own colours, fonts or grid is a defect.
 *
 * Imported tree-shaken: echarts/core plus only the chart types actually on the page.
 * Never the full bundle, never a CDN.
 */
import * as echarts from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef, type RefObject } from "react";
import type { EChartsCoreOption } from "echarts/core";

// Only what the charts on the page actually use. Line, custom-series, markPoint and
// markLine were registered for charts that were never built; registering a chart type
// pulls its whole implementation into the bundle.
echarts.use([BarChart, GridComponent, TooltipComponent, CanvasRenderer]);

export function cssVar(name: string, fallback: string): string {
  if (typeof window === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

/** A single-hue ramp derived from --color-accent at runtime, never a retyped hex. Used
 * only where a chart genuinely has more than one accent-toned series; most charts in
 * this build use exactly one accent weight plus --color-ink-muted (§10.3). */
export function accentRamp(steps = 3): string[] {
  const accent = cssVar("--color-accent", "#1B4D7A");
  const ramp = [accent];
  for (let i = 1; i < steps; i++) {
    ramp.push(`color-mix(in srgb, ${accent} ${100 - i * 22}%, white)`);
  }
  return ramp;
}

// ECharts' own option type is a huge discriminated union that doesn't spread cleanly —
// every chart composes `{ ...baseOption(), xAxis: {...} }`, so this stays a plain
// object type rather than EChartsCoreOption.
export interface BaseChartOption {
  color: string[];
  textStyle: Record<string, unknown>;
  grid: Record<string, unknown>;
  xAxis: Record<string, unknown>;
  yAxis: Record<string, unknown>;
  tooltip: Record<string, unknown>;
  animationDuration: number;
}

export function baseOption(): BaseChartOption {
  const rule = cssVar("--color-rule", "#E6E3DE");
  const ink = cssVar("--color-ink", "#16161A");
  const inkMuted = cssVar("--color-ink-muted", "#6B6B73");
  const accent = cssVar("--color-accent", "#1B4D7A");
  const surface = cssVar("--color-surface", "#FFFFFF");
  const sans = cssVar("--font-sans", "IBM Plex Sans, sans-serif");

  return {
    color: [accent, inkMuted, ink],
    textStyle: { fontFamily: sans, color: inkMuted },
    grid: { left: 96, right: 24, top: 24, bottom: 32, containLabel: true },
    xAxis: {
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: { color: inkMuted, fontFamily: sans },
    },
    yAxis: {
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: rule, width: 1 } },
      axisLabel: { color: inkMuted, fontFamily: sans, fontFeatureSettings: '"tnum"' },
    },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "line", lineStyle: { color: rule } },
      backgroundColor: surface,
      borderColor: rule,
      borderWidth: 1,
      textStyle: { color: ink, fontFamily: sans, fontFeatureSettings: '"tnum"' },
      extraCssText: "box-shadow: none;",
    },
    animationDuration: 0,
  };
}

/** Bar value labels. Tabular figures at the micro size, so a chart's numbers match the
 * tables around it rather than defaulting to ECharts' own sans at 12px. */
export function barLabel(overrides: Record<string, unknown> = {}) {
  return {
    show: true,
    fontFamily: cssVar("--font-sans", "IBM Plex Sans, sans-serif"),
    fontSize: 11,
    color: cssVar("--color-ink-muted", "#6B6B73"),
    fontFeatureSettings: '"tnum"',
    ...overrides,
  };
}

/** Lifecycle only: create on mount, update on option change, resize with the container,
 * dispose on unmount. No chart-specific logic belongs in this hook. */
export function useChart(
  ref: RefObject<HTMLDivElement | null>,
  option: Record<string, unknown>
) {
  const instance = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    instance.current = chart;
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
      instance.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ref]);

  useEffect(() => {
    instance.current?.setOption(option as EChartsCoreOption, true);
  }, [option]);

  return instance;
}
