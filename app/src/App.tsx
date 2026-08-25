import { Masthead } from "./components/Masthead";
import { Consolidation } from "./components/Consolidation";
import { VerificationBlock } from "./components/VerificationBlock";

/**
 * One route, three acts. Act 2 — the control findings — is next; it is deliberately
 * absent rather than stubbed, per the no-placeholder rule in AGENTS.md.
 */
export function App() {
  return (
    <div className="min-h-full flex flex-col">
      <Masthead />
      <main className="mx-auto w-full max-w-[1180px] px-8 grow">
        <div className="py-14">
          <Consolidation />
        </div>
        <hr className="rule" style={{ borderTopWidth: 1 }} />
        <div className="py-14">
          <VerificationBlock />
        </div>
      </main>
      <footer className="border-t rule">
        <div className="mx-auto max-w-[1180px] px-8 py-4 label">
          Every figure carries the trace_id of the query that produced it.
        </div>
      </footer>
    </div>
  );
}
