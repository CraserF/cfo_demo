import { Suspense, lazy, useMemo } from "react";

/**
 * Panels appear by existing. Drop a .tsx file with a default export into src/panels/
 * and it renders here — the shell is never edited to add one.
 */
const modules = import.meta.glob("../panels/*.tsx");

export function PanelGrid() {
  const panels = useMemo(
    () =>
      Object.keys(modules)
        .sort()
        .map((path) => ({
          path,
          name: path.split("/").pop()!.replace(/\.tsx$/, ""),
          Component: lazy(modules[path] as never),
        })),
    []
  );

  if (panels.length === 0) {
    return (
      <div className="card p-10 text-center">
        <p style={{ fontSize: "var(--text-lede)" }}>No panels yet.</p>
        <p className="mt-2" style={{ color: "var(--color-ink-muted)" }}>
          The tool has been verified as empty. Panels written to{" "}
          <span className="mono">app/src/panels/</span> appear here without touching the shell.
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {panels.map(({ path, name, Component }) => (
        <section key={path} className="card p-5">
          <h2 className="label mb-3">{name}</h2>
          <Suspense fallback={<div style={{ color: "var(--color-ink-subtle)" }}>Loading…</div>}>
            <Component />
          </Suspense>
        </section>
      ))}
    </div>
  );
}
