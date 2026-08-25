import { useRef, useState } from "react";
import { getReceipt } from "../lib/cube";

/**
 * The point of the demo: every figure on the page reaches its SQL in one click.
 *
 * Native <dialog>. showModal() gives the focus trap, the backdrop, Escape-to-close and
 * inertness of the rest of the page for free — which is all we were importing a
 * component library to get.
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
  const ref = useRef<HTMLDialogElement>(null);
  const [copied, setCopied] = useState(false);

  const copySql = () => {
    if (!receipt?.sql) return;
    navigator.clipboard.writeText(receipt.sql).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <>
      <button
        onClick={() => ref.current?.showModal()}
        className="label px-3 py-1.5 border rule shrink-0"
        style={{
          borderRadius: "var(--radius-card)",
          background: "var(--color-surface)",
          color: "var(--color-accent)",
          cursor: "pointer",
        }}
      >
        {trigger}
      </button>

      <dialog ref={ref} className="workings" onClick={(e) => {
        // Click the backdrop — i.e. the dialog element itself — to dismiss.
        if (e.target === ref.current) ref.current?.close();
      }}>
        <div className="flex items-start justify-between gap-6">
          <h2
            className="font-[family-name:var(--font-serif)]"
            style={{ fontSize: "var(--text-title)" }}
          >
            Show workings
          </h2>
          <button
            onClick={() => ref.current?.close()}
            className="label px-2 py-1 border rule"
            style={{ borderRadius: "var(--radius-card)", cursor: "pointer" }}
          >
            Close
          </button>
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
              className="mt-3 px-3 py-1.5 border rule"
              style={{
                borderRadius: "var(--radius-card)",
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
              <p
                key={c}
                className="mt-1"
                style={{ fontSize: "var(--text-micro)", color: "var(--color-ink-muted)" }}
              >
                · {c}
              </p>
            ))}
          </div>
        )}
      </dialog>
    </>
  );
}
