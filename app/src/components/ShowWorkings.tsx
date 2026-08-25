import { Dialog } from "@base-ui-components/react/dialog";
import { useState } from "react";
import { getReceipt } from "../lib/cube";

/**
 * §11.2 — the point of the demo. Every figure on the page reaches this in one click.
 * Built first, not bolted on last, so it never ends up covering panels written after it.
 *
 * Given a trace_id it shows the SQL, duration, row count, calling module and the
 * trace_id itself, all read from cube.receipts (§7.1 R1/R2) — no fetch, no reconstruction.
 */
export function ShowWorkings({
  traceId,
  trigger,
  caveats = [],
}: {
  traceId: string;
  trigger: React.ReactNode;
  caveats?: string[];
}) {
  const receipt = getReceipt(traceId);
  const [copied, setCopied] = useState(false);

  const copySql = () => {
    if (!receipt?.sql) return;
    navigator.clipboard.writeText(receipt.sql).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <Dialog.Root>
      <Dialog.Trigger
        className="mono"
        style={{
          color: "var(--color-accent)",
          background: "none",
          border: "none",
          padding: 0,
          cursor: "pointer",
          textDecoration: "underline",
          textUnderlineOffset: "2px",
        }}
      >
        {trigger}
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
            width: "min(720px, 92vw)",
            maxHeight: "84vh",
            overflowY: "auto",
            background: "var(--color-surface)",
            border: "1px solid var(--color-rule)",
            borderRadius: "var(--radius-card)",
            boxShadow: "none",
            padding: "1.5rem",
          }}
        >
          <div className="flex items-baseline justify-between gap-4">
            <Dialog.Title
              className="font-[family-name:var(--font-serif)]"
              style={{ fontSize: "var(--text-title)" }}
            >
              Show workings
            </Dialog.Title>
            <Dialog.Close
              aria-label="Close"
              style={{
                background: "none",
                border: "none",
                cursor: "pointer",
                color: "var(--color-ink-muted)",
                fontSize: "var(--text-lede)",
              }}
            >
              ×
            </Dialog.Close>
          </div>

          {!receipt ? (
            <p className="mt-4" style={{ color: "var(--color-ink-muted)" }}>
              No receipt recorded for trace <span className="mono">{traceId}</span>. The query
              log doesn't carry this trace_id — that is a defect, not a missing feature.
            </p>
          ) : (
            <>
              <pre
                className="mono mt-4 p-3 overflow-x-auto"
                style={{
                  background: "var(--color-sunken)",
                  border: "1px solid var(--color-rule)",
                  borderRadius: "var(--radius-card)",
                  whiteSpace: "pre-wrap",
                  userSelect: "text",
                }}
              >
                {receipt.sql}
              </pre>
              <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 label">
                <span>Duration: {receipt.duration_ms?.toFixed(1) ?? "—"} ms</span>
                <span>Rows: {receipt.row_count ?? "—"}</span>
                <span>Called by: {receipt.caller ?? "—"}</span>
              </div>
              <div className="mt-2 label tabular">trace_id {traceId}</div>
              <button
                onClick={copySql}
                className="mt-3 px-3 py-1.5 border"
                style={{
                  borderRadius: "var(--radius-card)",
                  borderColor: "var(--color-rule)",
                  background: "var(--color-surface)",
                  color: "var(--color-ink)",
                  cursor: "pointer",
                }}
              >
                {copied ? "Copied" : "Copy SQL"}
              </button>
            </>
          )}

          {caveats.length > 0 && (
            <div className="mt-4 pt-3 border-t rule">
              {caveats.map((c) => (
                <p key={c} className="mt-1" style={{ fontSize: "var(--text-micro)", color: "var(--color-ink-muted)" }}>
                  · {c}
                </p>
              ))}
            </div>
          )}
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
