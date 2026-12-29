import "@fontsource-variable/geist";
import "@fontsource-variable/jetbrains-mono";
import "./styles.css";
import "./experience.css";

import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { OrchestrixApplication } from "./app";
import { createQueryClient } from "./lib/queries";

const container = document.getElementById("root");
if (!container) throw new Error("Missing application mount point.");

createRoot(container).render(
  <StrictMode>
    <QueryClientProvider client={createQueryClient()}>
      {/* URL-backed controls must commit before the next filter or selection event. */}
      <BrowserRouter useTransitions={false}>
        <OrchestrixApplication />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
