import "@discord-mana/tokens/primitives.css";
import "@discord-mana/tokens/themes/dark.css";
import "@discord-mana/tokens/themes/ash.css";
import "@discord-mana/tokens/themes/light.css";
import "@discord-mana/tokens/themes/onyx.css";
import "@discord-mana/tokens/base.css";
import "@discord-mana/tokens/fonts.css";
import "@discord-mana/components/style.css";
import "@fontsource-variable/inter/index.css";
import "@discord-mana/messages/style.css";
import "./app.css";
import "./glass.css";

import { AppRoot } from "@discord-mana/components";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";

import { ApiError } from "./api/client.ts";
import { router } from "./router.tsx";
import { ThemeSettingsProvider, useThemeSettings } from "./theme.tsx";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      // Client errors (signed out, no token, not found) won't fix themselves.
      retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
    },
  },
});

const root = document.getElementById("root");
if (root === null) {
  throw new Error("Missing #root element.");
}

function Application() {
  const { preferences, resolvedTheme } = useThemeSettings();
  return <AppRoot theme={resolvedTheme} density={preferences.density} reducedMotion={preferences.motion}>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </AppRoot>;
}

window.history.scrollRestoration = "manual";

createRoot(root).render(
  <StrictMode>
    <ThemeSettingsProvider><Application /></ThemeSettingsProvider>
  </StrictMode>,
);
