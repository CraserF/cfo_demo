import { getFindings, type Finding } from "../lib/cube";
import { formatCount, formatMoney } from "../lib/format";
import { ShowWorkings } from "./ShowWorkings";

/**
 * Act 2. What the same tool found in the journal while it was in there.
 * Ranked high-severity first, then by the money the population touches.
 */
export function Findings() {
  const findings = getFindings();
  return (
    <section id="findings" className="scroll-mt-20">
      <p className="label">What else it found</p>
      <h2
        className="font-[family-name:var(--font-serif)] mt-3 max-w-[48ch]"
        style={{ fontSize: "var(--text-figure)", lineHeight: 1.25 }}
      >
Eight checks across 648,801 journal lines. Nothing here was told what to look for.
      </h2>

      <div className="mt-8 card">
        {findings.map((f, i) => (
          <Row key={f.id} finding={f} first={i === 0} />
        ))}
      </div>
      <p className="note mt-3">
        Each row states what its own figure counts, because they are not the same quantity —
        an out-of-balance amount and the value of entries under review measure different
        things, so the column does not rank across rows. None of them is an estimate of loss.
      </p>
    </section>
  );
}

function Row({ finding: f, first }: { finding: Finding; first: boolean }) {
  // Three states, not two. Found something / ran and found nothing / could not run.
  const clean = !f.insufficient_data && f.exception_count === 0;
  const rag = f.insufficient_data ? "ink-subtle" : clean ? "green" : f.severity === "high" ? "red" : "amber";
  const statusLabel = f.insufficient_data
    ? "Insufficient data"
    : clean
      ? "No exceptions"
      : f.severity;
  return (
    <details className={first ? "" : "border-t rule"}>
      <summary
        className="px-5 py-4 grid items-baseline gap-4 cursor-pointer list-none"
        style={{ gridTemplateColumns: "1fr 6rem 15rem" }}
      >
        <div>
          <div className="flex items-baseline gap-2">
            <span className="caret" aria-hidden style={{ color: "var(--color-ink-subtle)" }}>
              ›
            </span>
            <Dot rag={rag} />
            <span style={{ fontSize: "var(--text-lede)" }}>{f.title}</span>
            <span className="label" style={{ color: `var(--color-${rag})` }}>
              {statusLabel}
            </span>
          </div>
          <p className="note mt-1">
            {f.explanation}
          </p>
        </div>
        <div className="tabular text-right" style={{ color: "var(--color-ink-muted)" }}>
          {formatCount(f.exception_count)}
          <span className="label block">of {formatCount(f.population)}</span>
        </div>
        <div className="text-right">
          <div className="tabular">{formatMoney(f.value_at_risk)}</div>
          <span className="label block">{f.currency}</span>
          <span
            className="block mt-0.5"
            style={{ fontSize: "var(--text-micro)", color: "var(--color-ink-muted)" }}
          >
            {f.measure}
          </span>
        </div>
      </summary>

      <div className="px-5 pb-5">
        <p className="note mb-3">
          <span style={{ color: "var(--color-ink)" }}>Why these were picked: </span>
          {f.rule}
        </p>
        {f.sample.length === 0 ? (
          <p className="note">
            {f.insufficient_data ? (
              <>
                This control could not run: there was nothing in the tested population. That is
                a gap in the data, not a clean result.
              </>
            ) : (
              <>
                Ran against {formatCount(f.population)} lines and found nothing above the
                threshold.
                {f.observed_max !== null && f.observed_max_label ? (
                  <>
                    {" "}
                    The {f.observed_max_label} was{" "}
                    <strong>
                      {f.observed_max < 1 ? `${(f.observed_max * 100).toFixed(1)}%` : formatCount(f.observed_max)}
                    </strong>
                    , below where the threshold is set.
                  </>
                ) : null}{" "}
                That is a result, not a zero.
              </>
            )}
          </p>
        ) : (
          <>
            <div className="overflow-x-auto border rule" style={{ borderRadius: "var(--radius-card)" }}>
              <table className="w-full" style={{ borderCollapse: "collapse" }}>
                <thead>
                  <tr className="border-b rule">
                    {f.columns.map((c) => (
                      <th key={c} className="label px-3 py-2 text-left" style={{ fontWeight: 500 }}>
                        {c.replace(/_/g, " ")}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {f.sample.map((row, i) => (
                    <tr key={i} className="border-b rule">
                      {f.columns.map((c) => (
                        <Cell key={c} column={c} value={row[c]} />
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex items-center justify-between gap-6">
              <span className="note">
                Showing the {formatCount(f.sample.length)} largest of{" "}
                {formatCount(f.exception_count)}.
              </span>
              <ShowWorkings traceId={f.trace_id} trigger="Show workings" />
            </div>
          </>
        )}
      </div>
    </details>
  );
}

/** Columns whose numbers are identifiers or counts, not money. A GL account rendered as
 *  "400,490" is wrong, and a line number formatted as currency is worse. */
const IDENTIFIER = /(_id|_account|line_number|_code|^documents$|^lines$|^distinct_names$)/;

function Cell({ column, value }: { column: string; value: unknown }) {
  if (value === null || value === undefined) {
    return <td className="px-3 py-2" style={{ color: "var(--color-ink-subtle)" }}>—</td>;
  }
  if (typeof value === "number") {
    if (IDENTIFIER.test(column)) {
      const plain = /^(documents|lines|distinct_names)$/.test(column)
        ? value.toLocaleString("en-US")
        : String(value);
      return <td className="tabular px-3 py-2 text-right">{plain}</td>;
    }
    if (column === "tail_share") {
      return <td className="tabular px-3 py-2 text-right">{(value * 100).toFixed(1)}%</td>;
    }
    return <td className="tabular px-3 py-2 text-right">{formatMoney(value)}</td>;
  }
  if (typeof value === "boolean") {
    return <td className="px-3 py-2">{value ? "Yes" : "No"}</td>;
  }
  return <td className="px-3 py-2">{String(value)}</td>;
}

function Dot({ rag }: { rag: string }) {
  return (
    <span
      aria-hidden
      className="inline-block"
      style={{
        width: 7,
        height: 7,
        borderRadius: 7,
        background: `var(--color-${rag}, var(--color-ink-subtle))`,
      }}
    />
  );
}
