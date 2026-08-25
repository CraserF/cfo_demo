import { Dialog } from "@base-ui-components/react/dialog";
import { getMeta, cube } from "../lib/cube";

const SECTIONS = [
  { id: "attention", label: "Attention" },
  { id: "position", label: "Position" },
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
          <p className="label">Four entities · USD, EUR, GBP, SGD · {meta.rate_basis}</p>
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
  return (
    <Dialog.Root>
      <Dialog.Trigger
        className="px-3 py-1.5 border label"
        style={{
          borderRadius: "var(--radius-card)",
          borderColor: "var(--color-rule)",
          background: "var(--color-sunken)",
          cursor: "pointer",
        }}
      >
        Show workings
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Backdrop
          style={{ position: "fixed", inset: 0, background: "rgba(22,22,26,0.35)" }}
        />
        <Dialog.Popup
          style={{
            position: "fixed",
            top: "50%",
            left: "50%",
            transform: "translate(-50%, -50%)",
            width: "min(640px, 92vw)",
            maxHeight: "80vh",
            overflowY: "auto",
            background: "var(--color-surface)",
            border: "1px solid var(--color-rule)",
            borderRadius: "var(--radius-card)",
            padding: "1.5rem",
          }}
        >
          <Dialog.Title
            className="font-[family-name:var(--font-serif)]"
            style={{ fontSize: "var(--text-title)" }}
          >
            Every trace_id on this page
          </Dialog.Title>
          <p className="mt-1" style={{ color: "var(--color-ink-muted)" }}>
            {ids.length} quer{ids.length === 1 ? "y" : "ies"} behind the figures on screen.
            Expand a figure's own "Show workings" link for its SQL — this is the index.
          </p>
          {ids.length === 0 ? (
            <p className="mt-4" style={{ color: "var(--color-ink-subtle)" }}>
              No metrics or controls are wired into the cube yet, so there is nothing to
              index. This is the honest state, not an error.
            </p>
          ) : (
            <ul className="mt-4 divide-y" style={{ borderColor: "var(--color-rule)" }}>
              {ids.map((id) => (
                <li key={id} className="py-2 mono" style={{ fontSize: "var(--text-micro)" }}>
                  {id} — {cube.receipts[id].caller ?? "unknown caller"}
                </li>
              ))}
            </ul>
          )}
          <Dialog.Close
            className="mt-4 px-3 py-1.5 border"
            style={{
              borderRadius: "var(--radius-card)",
              borderColor: "var(--color-rule)",
              background: "var(--color-surface)",
              cursor: "pointer",
            }}
          >
            Close
          </Dialog.Close>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
