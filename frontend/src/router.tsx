import { createBrowserRouter } from "react-router";

import { BASE_PATH } from "./api/client.ts";

import { Layout } from "./components/Layout.tsx";
import { AboutPage, PrivacyPage, TermsPage } from "./pages/Legal.tsx";
import { AccountPage } from "./pages/Account.tsx";
import { AdminPage } from "./pages/Admin.tsx";
import { ConsolePage } from "./pages/Console.tsx";
import { CurrentPage } from "./pages/Current.tsx";
import { DemoPage } from "./pages/Demo.tsx";
import { HomePage } from "./pages/Home.tsx";
import { ImportPage } from "./pages/Import.tsx";
import { LegalAcceptPage } from "./pages/LegalAccept.tsx";
import { NotFoundPage } from "./pages/NotFound.tsx";
import { ServerPage } from "./pages/Server.tsx";
import { ServersPage } from "./pages/Servers.tsx";
import { SnapshotPage } from "./pages/Snapshot.tsx";
import { SnapshotsPage } from "./pages/Snapshots.tsx";
import { SettingsPage } from "./pages/Settings.tsx";

export const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <HomePage /> },
      { path: "demo", element: <DemoPage /> },
      { path: "current", element: <CurrentPage /> },
      { path: "profiles", element: <SnapshotsPage /> },
      { path: "profiles/import", element: <ImportPage /> },
      { path: "profiles/:profileId", element: <SnapshotPage /> },
      { path: "servers", element: <ServersPage /> },
      { path: "servers/:guildId", element: <ServerPage /> },
      { path: "account", element: <AccountPage /> },
      { path: "settings", element: <SettingsPage /> },
      { path: "console", element: <ConsolePage /> },
      { path: "admin", element: <AdminPage /> },
      { path: "legal/accept", element: <LegalAcceptPage /> },
      { path: "terms", element: <TermsPage /> },
      { path: "privacy", element: <PrivacyPage /> },
      { path: "about", element: <AboutPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
], { basename: BASE_PATH || "/" });
