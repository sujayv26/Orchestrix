import { fileURLToPath, URL } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const environment = loadEnv(mode, process.cwd(), "ORCHESTRIX_");
  const target = new URL(environment.ORCHESTRIX_API_TARGET || "http://127.0.0.1:8000");
  if (
    !["http:", "https:"].includes(target.protocol) ||
    target.username ||
    target.password ||
    target.pathname !== "/" ||
    target.search ||
    target.hash
  ) {
    throw new Error("ORCHESTRIX_API_TARGET must be an HTTP(S) origin.");
  }

  // Keep browser credentials and CSRF origin checks on the frontend origin.
  const proxy = {
    "^/api/v1(?:/|$)": { target: target.origin },
    // Forward old bookmarks to the redirect-only handlers, including /app?query.
    "^/app(?:[/?]|$)": { target: target.origin },
  };

  return {
    plugins: [react(), tailwindcss()],
    resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
    server: { proxy },
    preview: { proxy },
  };
});
