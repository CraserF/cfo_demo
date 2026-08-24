import type { ReactNode } from "react";

/**
 * Header, filter bar, content well. The filter controls are deliberately inert
 * placeholders — they get wired when there is something to filter, not before.
 */
export function AppShell({
  tab,
  onTabChange,
  children,
}: {
  tab: "verification" | "dashboard";
  onTabChange: (tab: "verification" | "dashboard") => void;
  children: ReactNode;
}) {
  return (
    <div className="min-h-full flex flex-col">
      <header className="border-b rule bg-[var(--color-surface)]">
        <div className="mx-auto max-w-[1180px] px-8 py-5 flex items-baseline justify-between">
          <div>
            <h1
              className="font-[family-name:var(--font-serif)]"
              style={{ fontSize: "var(--text-title)" }}
            >
              Group consolidation, FY2024
            </h1>
            <p className="label mt-1">Four entities · USD, EUR, GBP, SGD · fincon</p>
          </div>
          <nav className="flex gap-1" aria-label="Sections">
            {(["verification", "dashboard"] as const).map((t) => (
              <button
                key={t}
                onClick={() => onTabChange(t)}
                aria-current={tab === t ? "page" : undefined}
                className="px-3 py-1.5 border rule"
                style={{
                  borderRadius: "var(--radius-card)",
                  background: tab === t ? "var(--color-accent-weak)" : "transparent",
                  color: tab === t ? "var(--color-accent)" : "var(--color-ink-muted)",
                  textTransform: "capitalize",
                }}
              >
                {t}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <FilterBar />

      <main className="mx-auto w-full max-w-[1180px] px-8 py-8 grow">{children}</main>

      <footer className="border-t rule">
        <div className="mx-auto max-w-[1180px] px-8 py-4 label">
          Every number on this screen carries the trace_id of the query that produced it.
        </div>
      </footer>
    </div>
  );
}

function FilterBar() {
  const filters = [
    ["Entity", "All four"],
    ["Period", "FY2024 P1–P12"],
    ["Currency", "Functional"],
    ["Ledger", "0L"],
  ];
  return (
    <div className="border-b rule bg-[var(--color-sunken)]">
      <div className="mx-auto max-w-[1180px] px-8 py-2.5 flex gap-6 items-center">
        {filters.map(([label, value]) => (
          <div key={label} className="flex items-baseline gap-2">
            <span className="label">{label}</span>
            <span
              className="tabular"
              style={{ color: "var(--color-ink-muted)" }}
              title="Placeholder — filters are wired when there is something to filter"
            >
              {value}
            </span>
          </div>
        ))}
        <span className="label ml-auto">Filters inert until panels exist</span>
      </div>
    </div>
  );
}
