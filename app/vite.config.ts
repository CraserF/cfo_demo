import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

const ROOT = resolve(import.meta.dirname, "..");

/**
 * Dev-only bridge to the Python tool. The console does not compute anything: it asks
 * the CLI to run, then reads the ndjson the CLI writes. Same artefacts a terminal run
 * produces, so the screen can never disagree with the command line.
 */
function fincon(): Plugin {
  const send = (res: any, code: number, body: string, type = "application/json") => {
    res.statusCode = code;
    res.setHeader("Content-Type", type);
    res.setHeader("Cache-Control", "no-store");
    res.end(body);
  };
  const attach = (server: { middlewares: any }) => {
      server.middlewares.use("/api/verification", (_req: any, res: any) => {
        const path = resolve(ROOT, "out/verification.ndjson");
        send(res, 200, existsSync(path) ? readFileSync(path, "utf8") : "", "text/plain");
      });
      server.middlewares.use("/api/verification-plan", (_req: any, res: any) => {
        const path = resolve(ROOT, "out/verification-plan.json");
        send(res, 200, existsSync(path) ? readFileSync(path, "utf8") : "{}");
      });
      server.middlewares.use("/api/verify", (req: any, res: any) => {
        if (req.method !== "POST") return send(res, 405, `{"error":"POST only"}`);
        const python = resolve(ROOT, ".venv/bin/python");
        const child = spawn(python, ["-m", "fincon.cli", "verify", "--stagger-ms", "0"], {
          cwd: ROOT,
          stdio: "ignore",
          detached: true,
        });
        child.unref();
        send(res, 202, `{"started":true}`);
      });
  };

  // The same three endpoints in `vite dev` and `vite preview`, so the break-glass
  // preview of a built bundle behaves identically to the dev server.
  return {
    name: "fincon-bridge",
    configureServer: attach,
    configurePreviewServer: attach,
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), fincon()],
  // No strictPort and no fixed port. A stale server from an earlier run must never be
  // able to stop the demo starting — Vite picks the next free port and prints the URL.
  server: { host: "127.0.0.1", open: false },
  preview: { host: "127.0.0.1" },
  // Relative asset paths so the built bundle opens straight from file:// with wifi off.
  // This is the break-glass path if the dev server will not start on the day.
  base: "./",
  build: { outDir: "../out/static/app", emptyOutDir: true },
});
