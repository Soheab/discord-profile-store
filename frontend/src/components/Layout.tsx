import { Avatar, Button, Text } from "@discord-mana/components";
import { AnalyticsIcon, AngleBracketsIcon, CloudUploadIcon, FolderIcon, MenuIcon, ServerIcon, SettingsIcon, SparklesIcon, UserCircleIcon, UserIcon } from "@discord-mana/icons";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { api, appPath } from "../api/client.ts";
import { keys, useSession } from "../api/hooks.ts";
import { ErrorNotice, Loading, SourceCodeLink } from "./ui.tsx";

/** Pages anyone can open, signed in or not. */
const PUBLIC_PATHS = new Set(["/", "/demo", "/terms", "/privacy", "/about", "/settings"]);

function usePageScroll(path: string, hash: string) {
  useLayoutEffect(() => {
    const key = `profile-store-scroll:${path}`;
    let saved = 0;
    try { saved = Number(sessionStorage.getItem(key)) || 0; } catch { /* Storage is optional. */ }
    let restoring = true;
    const save = () => {
      if (restoring) return;
      try { sessionStorage.setItem(key, String(Math.max(0, window.scrollY))); } catch { /* Storage is optional. */ }
    };
    const stopRestoring = () => {
      restoring = false;
      observer.disconnect();
    };
    const restore = () => {
      if (!restoring) return;
      const anchor = hash ? document.getElementById(hash.slice(1)) : null;
      if (anchor) {
        anchor.scrollIntoView({ behavior: "instant" });
        stopRestoring();
      } else if (!hash) {
        window.scrollTo({ top: saved, behavior: "instant" });
        if (window.scrollY >= saved - 1) stopRestoring();
      }
    };
    const observer = new ResizeObserver(restore);
    observer.observe(document.body);
    restore();
    window.addEventListener("scroll", save, { passive: true });
    window.addEventListener("pagehide", save);
    const interactions = ["pointerdown", "touchstart", "wheel", "keydown"] as const;
    for (const event of interactions) window.addEventListener(event, stopRestoring, { passive: true });
    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", save);
      window.removeEventListener("pagehide", save);
      for (const event of interactions) window.removeEventListener(event, stopRestoring);
    };
  }, [path, hash]);
}

export function Layout() {
  const session = useSession();
  const location = useLocation();
  usePageScroll(location.pathname + location.search, location.hash);
  const navigate = useNavigate();
  const client = useQueryClient();
  const data = session.data;
  const user = data?.user ?? null;
  const signedIn = user !== null;
  const onServersTab = location.pathname === "/servers" || location.pathname.startsWith("/servers/");
  const [serverFilter, setServerFilter] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const serverListRef = useRef<HTMLUListElement | null>(null);

  const servers = useQuery({
    queryKey: keys.servers,
    queryFn: api.servers,
    enabled: onServersTab && user !== null && data?.legal_accepted === true && data.discord_connected === true,
  });

  useEffect(() => {
    if (!onServersTab || servers.data === undefined) {
      return;
    }
    const active = serverListRef.current?.querySelector<HTMLElement>(`a[href="${CSS.escape(location.pathname)}"]`);
    const list = serverListRef.current;
    if (active && list) {
      list.scrollTop = active.offsetTop - list.offsetTop - list.clientHeight / 2 + active.clientHeight / 2;
    }
  }, [location.pathname, onServersTab, servers.data]);

  useEffect(() => {
    if (data === undefined) {
      return;
    }
    const path = location.pathname;
    if (data.user === null && !PUBLIC_PATHS.has(path)) {
      void navigate("/", { replace: true });
    } else if (data.user !== null && !data.legal_accepted && path !== "/legal/accept" && !PUBLIC_PATHS.has(path)) {
      void navigate("/legal/accept", { replace: true });
    }
  }, [data, location.pathname, navigate]);

  const logout = async () => {
    await api.logout();
    client.clear();
    await navigate("/");
  };

  const serverQuery = serverFilter.trim().toLowerCase();
  const visibleServers =
    servers.data === undefined
      ? []
      : serverQuery === ""
        ? servers.data
        : servers.data.filter(
            (server) => server.name.toLowerCase().includes(serverQuery) || server.id.includes(serverQuery),
          );
  const savedServers = visibleServers.filter((server) => server.layout_count > 0);
  const otherServers = visibleServers.filter((server) => server.layout_count === 0);

  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <nav className="sidebar" aria-label="Main">
        <NavLink onClick={() => setMenuOpen(false)} to="/" className="brand">
          Profile Store
        </NavLink>
        <button
          type="button"
          className="menu-toggle"
          aria-expanded={menuOpen}
          aria-controls="sidebar-content"
          onClick={() => setMenuOpen((open) => !open)}
        >
          <MenuIcon size="xs" aria-hidden="true" /> {menuOpen ? "Close" : "Menu"}
        </button>
        <div id="sidebar-content" className={`sidebar-content${menuOpen ? " is-open" : ""}`}>
        {user !== null && data?.legal_accepted === true && (
          <ul className="nav">
            <li>
              <NavLink onClick={() => setMenuOpen(false)} to="/current"><UserCircleIcon size="xs" aria-hidden="true" /> Current profile</NavLink>
            </li>
            <li>
              <NavLink onClick={() => setMenuOpen(false)} to="/profiles" end>
                <FolderIcon size="xs" aria-hidden="true" /> Saved profiles
              </NavLink>
            </li>
            <li>
              <NavLink onClick={() => setMenuOpen(false)} to="/profiles/import"><CloudUploadIcon size="xs" aria-hidden="true" /> Import</NavLink>
            </li>
            <li>
              <NavLink onClick={() => setMenuOpen(false)} to="/servers" end>
                <ServerIcon size="xs" aria-hidden="true" /> Servers
              </NavLink>
              {onServersTab && servers.data !== undefined && servers.data.length > 0 && (
                <div className="nav-sub-wrap">
                  {servers.data.length > 10 && (
                    <input
                      type="search"
                      className="nav-sub-filter"
                      placeholder="Filter servers…"
                      aria-label="Filter servers in sidebar"
                      value={serverFilter}
                      onChange={(event) => setServerFilter(event.target.value)}
                    />
                  )}
                  <ul className="nav-sub" ref={serverListRef}>
                    {savedServers.map((server) => (
                      <li key={server.id}>
                        <NavLink onClick={() => setMenuOpen(false)} to={`/servers/${server.id}`} className="nav-sub-link">
                          {server.icon_url === null ? (
                            <span className="nav-server-icon" aria-hidden="true">
                              {server.name.slice(0, 1).toUpperCase()}
                            </span>
                          ) : (
                            <img className="nav-server-icon" src={server.icon_url} alt="" width={20} height={20} />
                          )}
                          <span className="nav-server-name">{server.name}</span>
                          <span className="nav-server-count">{server.layout_count}</span>
                        </NavLink>
                      </li>
                    ))}
                    {savedServers.length > 0 && otherServers.length > 0 && (
                      <li className="nav-sub-divider" aria-hidden="true" />
                    )}
                    {otherServers.map((server) => (
                      <li key={server.id}>
                        <NavLink onClick={() => setMenuOpen(false)} to={`/servers/${server.id}`} className="nav-sub-link">
                          {server.icon_url === null ? (
                            <span className="nav-server-icon" aria-hidden="true">
                              {server.name.slice(0, 1).toUpperCase()}
                            </span>
                          ) : (
                            <img className="nav-server-icon" src={server.icon_url} alt="" width={20} height={20} />
                          )}
                          <span className="nav-server-name">{server.name}</span>
                        </NavLink>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </li>
            <li>
              <NavLink onClick={() => setMenuOpen(false)} to="/account"><UserIcon size="xs" aria-hidden="true" /> Account</NavLink>
            </li>
            {data.features.api_console && (
              <li>
                <NavLink onClick={() => setMenuOpen(false)} to="/console"><AngleBracketsIcon size="xs" aria-hidden="true" /> API console</NavLink>
              </li>
            )}
            {data.features.admin && (
              <li>
                <NavLink onClick={() => setMenuOpen(false)} to="/admin"><AnalyticsIcon size="xs" aria-hidden="true" /> Analytics</NavLink>
              </li>
            )}
          </ul>
        )}
        <ul className="nav">
          {!signedIn && (
            <li>
              <NavLink onClick={() => setMenuOpen(false)} to="/demo"><SparklesIcon size="xs" aria-hidden="true" /> Demo</NavLink>
            </li>
          )}
          <li><NavLink onClick={() => setMenuOpen(false)} to="/settings"><SettingsIcon size="xs" aria-hidden="true" /> Settings</NavLink></li>
        </ul>
        <div className="sidebar-footer">
          {user !== null ? (
            <div className="me">
              <Avatar src={user.avatar_url} size="SIZE_32" aria-label="" />
              <div className="me-name">
                <Text variant="body-sm/semibold" lineClamp={1}>
                  {user.display_name}
                </Text>
                <Text variant="body-xs/normal" color="text-muted" lineClamp={1}>
                  @{user.username}
                </Text>
              </div>
              <Button variant="secondary" size="xs" text="Log out" onClick={() => void logout()} />
            </div>
          ) : (
            <a className="link-button link-button-primary" href={appPath("/auth/login")}>
              Log in with Discord
            </a>
          )}
          <div className="legal-links">
            <NavLink onClick={() => setMenuOpen(false)} to="/terms">Terms</NavLink>
            <NavLink onClick={() => setMenuOpen(false)} to="/privacy">Privacy</NavLink>
            <NavLink onClick={() => setMenuOpen(false)} to="/about">About</NavLink>
            <SourceCodeLink />
          </div>
        </div>
        </div>
      </nav>
      <main id="main-content" className="content" tabIndex={-1}>
        {session.isPending ? (
          <Loading />
        ) : session.isError ? (
          <ErrorNotice error={session.error} onRetry={() => void session.refetch()} />
        ) : (
          <Outlet />
        )}
      </main>
    </div>
  );
}
