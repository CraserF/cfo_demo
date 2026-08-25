import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles/theme.css";
import { App } from "./App";
import { getMeta } from "./lib/cube";
import { setDecimalsCutoff } from "./lib/format";

// One number, from fincon.config, injected once. Never retyped in the frontend.
setDecimalsCutoff(getMeta().decimals_cutoff);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
