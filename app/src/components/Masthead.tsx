import { useRef } from "react";
import { getMeta, cube } from "../lib/cube";

// These must match the ids the section components actually render. Two of them pointed at
// sections that had been renamed, so the links did nothing.
const SECTIONS = [
  { id: "consolidation", label: "The error" },
  { id: "bridge", label: "Where from" },
  { id: "statements", label: "Statements" },
  { id: "findings", label: "Findings" },
  { id: "proof", label: "Proof" },
];

export function Masthead() {
  const meta = getMeta();
  return (
    <header
      className="sticky top-0 z-10 border-b rule"
      style={{ background: "var(--color-surface)", height: "64px" }}
    >
      <div className="mx-auto max-w-[1180px] h-full px-8 flex items-center justify-between gap-8">
        <div>
          <h1
            className="font-[family-name:var(--font-serif)]"
            style={{ fontSize: "var(--text-title)" }}
          >
            Group consolidation · {meta.fiscal_scope}
          </h1>
          <p className="label">Four companies · US, Europe, UK, Singapore · converted at the {meta.rate_basis}</p>
        </div>
        <nav className="flex items-center gap-5 shrink-0" aria-label="Sections">
          {SECTIONS.map((s) => (
            <a
              key={s.id}
              href={`#${s.id}`}
              className="label"
              style={{ color: "var(--color-ink-muted)" }}
            >
              {s.label}
            </a>
          ))}
          <TraceIndex />
        </nav>
      </div>
    </header>
  );
}

/** The masthead's global "Show workings" affordance (§8.0): every trace_id in the cube,
 * in one list. Individual figures also carry their own inline ShowWorkings dialog
 * (§11.2); this is the whole-page index. */
function TraceIndex() {
  const ids = Object.keys(cube.receipts);
  const ref = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button
        onClick={() => ref.current?.showModal()}
        className="px-3 py-1.5 border rule label"
        style={{
          borderRadius: "var(--radius-card)",
          background: "var(--color-sunken)",
          cursor: "pointer",
        }}
      >
        Show workings
      </button>

      <dialog
        ref={ref}
        className="workings"
        onClick={(e) => {
          if (e.target === ref.current) ref.current?.close();
        }}
      >
        <h2
          className="font-[family-name:var(--font-serif)]"
          style={{ fontSize: "var(--text-title)" }}
        >
          Every query behind this page
        </h2>
        <p className="mt-1" style={{ color: "var(--color-ink-muted)" }}>
          Every figure on this page came from one of these {ids.length} queries against the
          ledger. Each figure has its own "Show workings" link with the query behind it —
          this is the full list.
        </p>
        {ids.length === 0 ? (
          <p className="mt-4" style={{ color: "var(--color-ink-muted)" }}>
            Nothing has been calculated yet, so there is nothing to list. That is the
            honest state, not an error.
          </p>
        ) : (
          <ul className="mt-4">
            {ids.map((id) => (
              <li
                key={id}
                className="py-2 mono border-b rule"
                style={{ fontSize: "var(--text-micro)" }}
              >
                {id.slice(0, 8)} — {(cube.receipts[id].caller ?? "").replace("fincon.", "").replace(/_/g, " ") || "unknown"}
              </li>
            ))}
          </ul>
        )}
        <button
          onClick={() => ref.current?.close()}
          className="mt-4 px-3 py-1.5 border rule"
          style={{
            borderRadius: "var(--radius-card)",
            background: "var(--color-surface)",
            cursor: "pointer",
          }}
        >
          Close
        </button>
      </dialog>
    </>
  );
}
