import { Accordion } from "@base-ui-components/react/accordion";
import { Progress } from "@base-ui-components/react/progress";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  STATUS_COLOR,
  STATUS_LABEL,
  fetchChecks,
  fetchPlan,
  startVerification,
  type Check,
  type PlannedCheck,
} from "../lib/verification";

/**
 * The first screen an executive sees, and the same screen they see at minute 22.
 *
 * It opens showing what is ABOUT to be checked, greyed out, so the room can read the
 * list before anything runs. Then rows land one at a time, staggered, each expandable
 * into the SQL, hash or command that established it.
 *
 * Nothing here computes. Every status comes from the CLI.
 */
export function VerificationConsole() {
  const [plan, setPlan] = useState<PlannedCheck[]>([]);
  const [stagger, setStagger] = useState(400);
  const [revealed, setRevealed] = useState<Check[]>([]);
  const [running, setRunning] = useState(false);
  const [startedAt, setStartedAt] = useState<Date | null>(null);
  const queue = useRef<Check[]>([]);
  const poller = useRef<number | null>(null);
  const drainer = useRef<number | null>(null);

  useEffect(() => {
    fetchPlan().then(({ plan, stagger_ms }) => {
      setPlan(plan);
      setStagger(Math.max(stagger_ms, 400));
    });
  }, []);

  const stop = useCallback(() => {
    if (poller.current) window.clearInterval(poller.current);
    if (drainer.current) window.clearInterval(drainer.current);
    poller.current = null;
    drainer.current = null;
  }, []);

  useEffect(() => stop, [stop]);

  const run = useCallback(async () => {
    stop();
    setRevealed([]);
    queue.current = [];
    setRunning(true);
    setStartedAt(new Date());
    await startVerification();

    // Poll the file the CLI is writing, and reveal one row at a time so the room can
    // actually read them.
    let seen = 0;
    poller.current = window.setInterval(async () => {
      const checks = await fetchChecks();
      if (checks.length > seen) {
        queue.current.push(...checks.slice(seen));
        seen = checks.length;
      }
    }, 150);

    drainer.current = window.setInterval(() => {
      const next = queue.current.shift();
      if (next) {
        setRevealed((prev) => [...prev, next]);
        return;
      }
      // Nothing left in the queue and the plan is satisfied: we are done.
      setRevealed((prev) => {
        if (plan.length > 0 && prev.length >= plan.length) {
          stop();
          setRunning(false);
        }
        return prev;
      });
    }, stagger);
  }, [plan.length, stagger, stop]);

  const byId = useMemo(() => new Map(revealed.map((c) => [c.id, c])), [revealed]);
  const groups = useMemo(() => {
    const order: string[] = [];
    const map = new Map<string, PlannedCheck[]>();
    for (const p of plan) {
      if (!map.has(p.group)) {
        map.set(p.group, []);
        order.push(p.group);
      }
      map.get(p.group)!.push(p);
    }
    return order.map((g) => ({ group: g, checks: map.get(g)! }));
  }, [plan]);

  const done = revealed.length;
  const total = plan.length || 12;
  const failures = revealed.filter((c) => c.status === "fail").length;
  const duration = revealed.reduce((sum, c) => sum + c.ms, 0);

  return (
    <div className="card">
      <div className="px-6 py-5 border-b rule flex items-start justify-between gap-8">
        <div>
          <h2 className="font-[family-name:var(--font-serif)]" style={{ fontSize: "var(--text-title)" }}>
            Verification
          </h2>
          <p className="mt-1" style={{ color: "var(--color-ink-muted)", maxWidth: "56ch" }}>
            What this tool does and does not contain, established before it computes anything.
            Each line expands into the query, hash or command that proves it.
          </p>
        </div>
        <button
          onClick={run}
          disabled={running}
          className="px-4 py-2 border"
          style={{
            borderRadius: "var(--radius-card)",
            background: running ? "var(--color-sunken)" : "var(--color-accent)",
            borderColor: running ? "var(--color-rule)" : "var(--color-accent)",
            color: running ? "var(--color-ink-subtle)" : "#fff",
            whiteSpace: "nowrap",
          }}
        >
          {running ? "Running…" : "Run verification"}
        </button>
      </div>

      <Progress.Root value={total ? (done / total) * 100 : 0}>
        <Progress.Track
          className="h-[2px] w-full"
          style={{ background: "var(--color-sunken)", display: "block" }}
        >
          <Progress.Indicator
            className="h-full block"
            style={{ background: "var(--color-accent)", transition: "width 200ms linear" }}
          />
        </Progress.Track>
      </Progress.Root>

      <div className="divide-y" style={{ borderColor: "var(--color-rule)" }}>
        {groups.map(({ group, checks }) => {
          const results = checks.map((c) => byId.get(c.id)).filter(Boolean) as Check[];
          const seal = group === "The seal";
          return (
            <section key={group} className={seal ? "bg-[var(--color-sunken)]" : undefined}>
              <div className="px-6 pt-5 pb-2 flex items-baseline justify-between">
                <h3
                  className={seal ? "font-[family-name:var(--font-serif)]" : "label"}
                  style={seal ? { fontSize: "var(--text-lede)" } : undefined}
                >
                  {group}
                </h3>
                <span className="label tabular">
                  {results.length} / {checks.length}
                </span>
              </div>
              <Accordion.Root className="px-2 pb-3">
                {checks.map((planned) => {
                  const result = byId.get(planned.id);
                  return (
                    <Accordion.Item
                      key={planned.id}
                      value={planned.id}
                      disabled={!result}
                      className="border-b last:border-b-0"
                      style={{ borderColor: "var(--color-rule)" }}
                    >
                      <Accordion.Header>
                        <Accordion.Trigger
                          className={`w-full text-left px-4 py-3 flex gap-4 items-baseline ${
                            result ? "row-in" : ""
                          }`}
                          style={{ opacity: result ? 1 : 0.38, cursor: result ? "pointer" : "default" }}
                        >
                          <StatusChip status={result?.status} />
                          <span className="mono" style={{ color: "var(--color-ink-subtle)", width: "2rem" }}>
                            {planned.id}
                          </span>
                          <span className="grow">
                            <span style={{ fontSize: "var(--text-lede)" }}>{planned.label}</span>
                            {result && (
                              <span className="block mt-0.5" style={{ color: "var(--color-ink-muted)" }}>
                                {result.detail}
                              </span>
                            )}
                          </span>
                          <span className="mono tabular" style={{ color: "var(--color-ink-subtle)" }}>
                            {result ? `${result.ms.toFixed(0)} ms` : "—"}
                          </span>
                        </Accordion.Trigger>
                      </Accordion.Header>
                      <Accordion.Panel>
                        <pre
                          className="mono mx-4 mb-3 p-3 overflow-x-auto"
                          style={{
                            background: "var(--color-surface)",
                            border: "1px solid var(--color-rule)",
                            borderRadius: "var(--radius-card)",
                            whiteSpace: "pre-wrap",
                          }}
                        >
                          {result?.evidence || "No evidence recorded."}
                        </pre>
                      </Accordion.Panel>
                    </Accordion.Item>
                  );
                })}
              </Accordion.Root>
            </section>
          );
        })}
      </div>

      <div className="px-6 py-4 border-t rule flex justify-between label">
        <span>
          {startedAt ? `Run at ${startedAt.toLocaleTimeString()}` : "Not yet run"}
          {failures > 0 && (
            <span style={{ color: "var(--color-red)" }}> · {failures} failed</span>
          )}
        </span>
        <span className="tabular">
          {done} of {total} checks · {duration.toFixed(0)} ms
        </span>
      </div>
    </div>
  );
}

function StatusChip({ status }: { status?: Check["status"] }) {
  if (!status) {
    return (
      <span className="label" style={{ width: "3.6rem", color: "var(--color-ink-subtle)" }}>
        Pending
      </span>
    );
  }
  const { fg, bg } = STATUS_COLOR[status];
  return (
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
      }}
    >
      {STATUS_LABEL[status]}
    </span>
  );
}
