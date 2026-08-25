import { Masthead } from "./components/Masthead";
import { Consolidation } from "./components/Consolidation";
import { Bridge } from "./components/Bridge";
import { Statements } from "./components/Statements";
import { Findings } from "./components/Findings";
import { VerificationBlock } from "./components/VerificationBlock";

/**
 * One route, three acts: the consolidation error, what else the tool found, and the
 * proof that neither was arrived at by looking at an answer key.
 */
export function App() {
  return (
    <div className="min-h-full flex flex-col">
      <Masthead />
      <main className="mx-auto w-full max-w-[1180px] px-8 grow">
        {/* Act 1 carries the argument, so it gets more air than what supports it. */}
        <div className="pt-16 pb-20">
          <Consolidation />
        </div>
        <hr className="rule" style={{ borderTopWidth: 1 }} />
        <div className="py-12">
          <Bridge />
        </div>
        <hr className="rule" style={{ borderTopWidth: 1 }} />
        <div className="py-12">
          <Statements />
        </div>
        <hr className="rule" style={{ borderTopWidth: 1 }} />
        <div className="py-12">
          <Findings />
        </div>
        <hr className="rule" style={{ borderTopWidth: 1 }} />
        <div className="py-12">
          <VerificationBlock />
        </div>
      </main>
      <footer className="border-t rule">
        <div className="mx-auto max-w-[1180px] px-8 py-4 label">
          Every figure on this page was read from the ledger by a query you can see.
        </div>
      </footer>
    </div>
  );
}
