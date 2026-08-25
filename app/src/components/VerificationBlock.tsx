import { useMemo } from "react";
import { getMeta, getVerification, type VerificationRow, type VerificationStatus } from "../lib/cube";

const STATUS_LABEL: Record<VerificationStatus, string> = {
  pass: "Pass",
  fail: "Fail",
  empty: "Empty",
  info: "Info",
};

const STATUS_COLOR: Record<VerificationStatus, { fg: string; bg: string }> = {
  pass: { fg: "var(--color-green)", bg: "var(--color-green-bg)" },
  fail: { fg: "var(--color-red)", bg: "var(--color-red-bg)" },
  empty: { fg: "var(--color-ink-subtle)", bg: "var(--color-sunken)" },
  info: { fg: "var(--color-accent)", bg: "var(--color-accent-weak)" },
};

/**
 * §8.3 — the point of the demo. The four label columns were removed before this
 * warehouse existed. S3 reads back every attempt to open the quarantine — including any
 * this session made.
 */
export function VerificationBlock() {
  const rows = getVerification();
  const stagger = getMeta().verify_stagger_ms;

  const groups = useMemo(() => {
    const order: string[] = [];
    const map = new Map<string, VerificationRow[]>();
    for (const r of rows) {
      if (!map.has(r.group)) {
        map.set(r.group, []);
        order.push(r.group);
      }
      map.get(r.group)!.push(r);
    }
    return order.map((group) => ({ group, rows: map.get(group)! }));
  }, [rows]);

  if (rows.length === 0) {
    return (
      <div
        className="p-6"
        style={{ border: "1px solid var(--color-rule)", borderRadius: "var(--radius-card)" }}
      >
        <p style={{ color: "var(--color-ink-muted)" }}>
          No verification results yet. Run <span className="mono">make verify</span> then{" "}
          <span className="mono">make cube</span>.
        </p>
      </div>
    );
  }

  const failures = rows.filter((r) => r.status === "fail").length;
  let index = 0;

  return (
    <section id="proof" className="scroll-mt-20">
      <p className="label">How we know</p>
      <h2
        className="font-[family-name:var(--font-serif)] mt-3 max-w-[48ch]"
        style={{ fontSize: "var(--text-figure)", lineHeight: 1.25 }}
      >
        Twelve checks, run against the ledger every time this page is built.
      </h2>

      <p className="note mt-4">
        Nothing on this page is asserted. Each line below is a question put to the ledger and
        the answer it gave, and each one opens to show exactly what was asked. Three of them
        exist to prove the tool was never shown which entries were the suspicious ones.
      </p>

      <div className="card mt-8">
      {groups.map(({ group, rows: groupRows }) => {
        const isSeal = group === "The seal";
        return (
          <section key={group} className={isSeal ? "" : undefined} style={isSeal ? { background: "var(--color-sunken)" } : undefined}>
            <div className="px-6 pt-5 pb-2">
              <h3
                className={isSeal ? "font-[family-name:var(--font-serif)]" : "label"}
                style={isSeal ? { fontSize: "var(--text-lede)" } : undefined}
              >
                {group}
              </h3>
              {isSeal && (
                <p className="mt-1" style={{ color: "var(--color-ink-muted)", maxWidth: "62ch" }}>
                  This dataset came with an answer key — a list of which entries were planted
                  as suspicious. It was removed before the ledger was ever loaded and locked
                  away. Every attempt to open it is recorded, and the last line here reads
                  that record back.
                </p>
              )}
            </div>
            <div className="px-2 pb-3">
              {groupRows.map((row) => {
                // Staggered entry, in CSS. theme.css disables it under
                // prefers-reduced-motion, so there is nothing to branch on here.
                const delay = (index++ * stagger) / 1000;
                const { fg, bg } = STATUS_COLOR[row.status];
                return (
                  <div
                    key={row.id}
                    className="row-in"
                    style={{ animationDelay: `${delay}s` }}
                  >
                    <details
                      className="border-b last:border-b-0"
                      style={{ borderColor: "var(--color-rule)" }}
                    >
                      <summary
                        className="w-full text-left px-4 py-3 flex gap-4 items-baseline"
                        style={{ cursor: "pointer" }}
                      >
                        <span className="caret" aria-hidden style={{ color: "var(--color-ink-subtle)", flexShrink: 0 }}>
                          ›
                        </span>
                        <span
                          className="label"
                          style={{
                            width: "3.6rem",
                            color: fg,
                            background: bg,
                            border: `1px solid ${fg}33`,
                            borderRadius: "3px",
                            padding: "1px 6px",
                            textAlign: "center",
                            flexShrink: 0,
                          }}
                        >
                          {STATUS_LABEL[row.status]}
                        </span>
                        <span className="mono" style={{ color: "var(--color-ink-subtle)", width: "2rem", flexShrink: 0 }}>
                          {row.id}
                        </span>
                        <span className="grow">
                          <span style={{ fontSize: "var(--text-lede)" }}>{row.label}</span>
                          <span className="block mt-0.5" style={{ color: "var(--color-ink-muted)" }}>
                            {row.detail}
                          </span>
                        </span>
                        <span className="mono tabular" style={{ color: "var(--color-ink-subtle)", flexShrink: 0 }}>
                          {row.ms.toFixed(0)} ms
                        </span>
                      </summary>
                      
                        <pre
                          className="mono mx-4 mb-3 p-3 overflow-x-auto"
                          style={{
                            background: "var(--color-surface)",
                            border: "1px solid var(--color-rule)",
                            borderRadius: "var(--radius-card)",
                            whiteSpace: "pre-wrap",
                          }}
                        >
                          {row.evidence || "Nothing recorded for this check — that is a fault, not a result."}
                        </pre>
                      
                    </details>
                  </div>
                );
              })}
            </div>
          </section>
        );
      })}
      <div className="px-6 py-4 border-t rule flex justify-between label">
        <span>
          {failures > 0 ? (
            <span style={{ color: "var(--color-red)" }}>{failures} check(s) failed</span>
          ) : (
            "Every check passed"
          )}
        </span>
        <span className="tabular">{rows.length} checks, re-run on every build</span>
      </div>
      </div>
    </section>
  );
}
