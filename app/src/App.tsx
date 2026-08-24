import { useState } from "react";
import { AppShell } from "./components/AppShell";
import { PanelGrid } from "./components/PanelGrid";
import { VerificationConsole } from "./components/VerificationConsole";

export function App() {
  const [tab, setTab] = useState<"verification" | "dashboard">("verification");
  return (
    <AppShell tab={tab} onTabChange={setTab}>
      {tab === "verification" ? <VerificationConsole /> : <PanelGrid />}
    </AppShell>
  );
}
