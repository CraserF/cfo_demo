import { useRef, useState } from "react";
import { getReceipt } from "../lib/cube";

/**
 * Every figure on the page reaches the query that produced it in one click. Written for
 * the person being shown the number, not the person who wrote the query.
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
            How this number was worked out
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
            We cannot show the working for this figure — the record of the query that
            produced it is missing. That is a fault worth reporting, not a number to trust.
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
            <div className="mt-3 flex flex-wrap gap-x-8 gap-y-1 note">
              <span>
                Read <strong className="tabular">{receipt.row_count ?? "—"}</strong> rows
                straight from the ledger
              </span>
              <span>
                Took <strong className="tabular">{receipt.duration_ms?.toFixed(1) ?? "—"}</strong> ms
              </span>
              <span className="tabular">Reference {traceId.slice(0, 8)}</span>
            </div>
            <p className="note mt-3">
              This is the query itself, not a description of it. Anyone can re-run it against
              the same ledger and get the same answer.
            </p>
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
              {copied ? "Copied" : "Copy the query"}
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
