import { InlineNotice, Text } from "@discord-mana/components";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { ApiError, api } from "../api/client.ts";
import { keys, useSession } from "../api/hooks.ts";
import { ErrorNotice, Loading, Page, Section } from "../components/ui.tsx";

export function ServersPage() {
  const [filter, setFilter] = useState("");
  const session = useSession();
  const connected = session.data?.discord_connected === true;
  const servers = useQuery({
    queryKey: keys.servers,
    queryFn: api.servers,
    enabled: connected,
  });

  if (!connected) {
    return (
      <Page title="Servers">
        <InlineNotice
          type="info"
          message={
            <>
              Connect your Discord account on the <Link to="/account">Account</Link> page to manage per-server
              profiles.
            </>
          }
        />
      </Page>
    );
  }

  if (servers.isPending) {
    return <Loading />;
  }

  if (servers.isError) {
    if (servers.error instanceof ApiError && servers.error.status === 403) {
      return (
        <Page title="Servers">
          <InlineNotice type="warning" title="Nitro required" message={servers.error.message} />
        </Page>
      );
    }
    return <ErrorNotice error={servers.error} onRetry={() => void servers.refetch()} />;
  }

  if (servers.data.length === 0) {
    return (
      <Page title="Servers">
        <InlineNotice type="info" message="No servers found for this account." />
      </Page>
    );
  }

  const query = filter.trim().toLowerCase();
  const visibleServers = servers.data.filter(
    (server) => server.name.toLowerCase().includes(query) || server.id.includes(query),
  );

  return (
    <Page title="Servers">
      <Section title="Select a server">
        <Text variant="body-sm/normal" color="text-muted">
          Choose a server to edit its profile or manage saved layouts.
        </Text>
        <input
          type="search"
          className="nav-sub-filter server-filter"
          placeholder="Filter servers…"
          aria-label="Filter servers"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
        />
        {visibleServers.length === 0 ? (
          <Text variant="body-sm/normal" color="text-muted">No matching servers.</Text>
        ) : (
          <ul className="server-list">
            {visibleServers.map((server) => (
              <li key={server.id}>
                <Link className="server-row server-row-link" to={`/servers/${server.id}`}>
                  <span className="server-row-main">
                    {server.icon_url === null ? (
                      <span className="server-icon" aria-hidden="true">{server.name.slice(0, 1).toUpperCase()}</span>
                    ) : (
                      <img className="server-icon" src={server.icon_url} alt="" />
                    )}
                    <span>{server.name}</span>
                  </span>
                  {server.layout_count > 0 && <span className="nav-server-count">{server.layout_count}</span>}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </Page>
  );
}
