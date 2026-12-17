import {
  EyeIcon,
  FolderIcon,
  SaveIcon,
  ServerIcon,
  ShareIcon,
  ShieldLockIcon,
  SparklesIcon,
} from "@discord-mana/icons";
import { InlineNotice, Stack, Text } from "@discord-mana/components";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { api, appPath } from "../api/client.ts";
import { keys, useCatalog, useSession } from "../api/hooks.ts";
import type { SessionState } from "../api/schema.ts";
import { ProfileCard } from "../components/ProfileCard.tsx";
import { LinkButton, Loading, Page, Section, SourceCodeLink, formatDate } from "../components/ui.tsx";
import { DEFAULT_DEMO_PRESET, DEMO_PRESETS } from "../data/demoPresets.ts";

export function HomePage() {
  const session = useSession();
  if (session.isPending) {
    return <Loading />;
  }
  const data = session.data;

  if (data === undefined || data.user === null) {
    return <LandingHome />;
  }

  if (!data.legal_accepted) {
    return (
      <Page title="Profile Store">
        <InlineNotice
          type="info"
          title="Before you continue"
          message="Review and accept the Terms of Service and Privacy Policy to finish setting up your account."
        />
        <div>
          <LinkButton to="/legal/accept" text="Review Terms & Privacy" variant="primary" />
        </div>
      </Page>
    );
  }

  return <SignedInHome data={data} displayName={data.user.display_name} />;
}

const FEATURES = [
  {
    icon: FolderIcon,
    title: "Full profile snapshots",
    body: "Save your whole global profile under a name, including binary copies of your avatar and banner so old looks still work even if Discord CDN links change later.",
  },
  {
    icon: ServerIcon,
    title: "Per-server layouts",
    body: "Keep separate nicknames, bios, avatars, banners, and themes for different servers. Switch layouts whenever you want without redoing each server by hand.",
  },
  {
    icon: EyeIcon,
    title: "Local drafts & diff previews",
    body: "Preview changes on a Discord-style card before applying them. You see an exact field-by-field diff first, and local concept drafts stay in your browser storage.",
  },
  {
    icon: ShareIcon,
    title: "Shareable bundles",
    body: "Export only the parts of a profile you want to share into a .profilestore.json file (badge settings are excluded by default) so friends can preview and import it.",
  },
] as const;

const SAVED_FIELDS = [
  { label: "Identity", detail: "Display name, server nickname, pronouns, bio, personal note, and server tag." },
  { label: "Media", detail: "Avatar and banner images stored as copies alongside your snapshot, plus recent avatar picking." },
  { label: "Styling", detail: "Banner accent colour, Nitro primary and accent theme colours, and display name font, effect, and gradient colours." },
  { label: "Collectibles & extras", detail: "Avatar decorations, nameplates, profile effects, profile frames, typing indicator style, and badge order or visibility." },
] as const;

function LandingHome() {
  const [presetIndex, setPresetIndex] = useState(0);
  const activePreset = DEMO_PRESETS[presetIndex] ?? DEFAULT_DEMO_PRESET;

  return (
    <section className="page landing-page">
      <div className="panel landing-hero">
        <div className="landing-hero-copy">
          <h1 className="landing-title">Save and switch your Discord profiles</h1>
          <Text variant="body-md/normal" color="text-muted">
            Changing your Discord profile by hand gets old fast when you have to re-upload your avatar and banner,
            re-pick theme colours, and rewrite your bio every time. Profile Store lets you save whole looks as
            snapshots and swap back to them anytime.
          </Text>
          <Text variant="body-sm/normal" color="text-muted">
            Works for both global profiles and per-server Nitro layouts, with live local previews before anything
            touches Discord.
          </Text>
          <Stack direction="horizontal" gap={10} wrap>
            <a className="link-button link-button-primary" href={appPath("/auth/login")}>
              Log in with Discord
            </a>
            <LinkButton to="/demo" icon={SparklesIcon} text="Try the demo" />
            <LinkButton to="/about" text="How it works" />
          </Stack>
          <Text variant="body-xs/normal" color="text-muted">
            No account needed for the demo. Everything runs locally in your browser.
          </Text>
        </div>

        <div className="landing-hero-preview">
          <ProfileCard look={activePreset.look} />
          <fieldset className="landing-preset-bar">
            <legend className="visually-hidden">Try sample profile snapshots</legend>
            {DEMO_PRESETS.map((preset, index) => (
              <button
                key={preset.id}
                type="button"
                className={`landing-preset-tab${index === presetIndex ? " is-active" : ""}`}
                aria-pressed={index === presetIndex}
                onClick={() => setPresetIndex(index)}
              >
                {preset.name}
              </button>
            ))}
          </fieldset>
          <div className="landing-preview-footer">
            <Text variant="body-xs/normal" color="text-muted">
              {activePreset.tagline}
            </Text>
            <Link to="/demo">Open in demo →</Link>
          </div>
        </div>
      </div>

      <section aria-labelledby="features-heading" className="landing-section">
        <div className="landing-section-head">
          <h2 id="features-heading" className="section-title">What you can do</h2>
          <Text variant="body-sm/normal" color="text-muted">
            Designed to feel close to Discord while giving you a proper way to organize and reuse profile setups.
          </Text>
        </div>
        <div className="feature-grid">
          {FEATURES.map((feature) => {
            const Icon = feature.icon;
            return (
              <article key={feature.title} className="panel feature-card">
                <div className="feature-icon" aria-hidden="true">
                  <Icon size="sm" />
                </div>
                <h3 className="feature-title">{feature.title}</h3>
                <Text variant="body-sm/normal" color="text-muted">
                  {feature.body}
                </Text>
              </article>
            );
          })}
        </div>
      </section>

      <Section
        title="What a snapshot saves"
        description="When you apply a snapshot, only the fields that actually differ from your live profile are sent."
      >
        <div className="saved-fields-grid">
          {SAVED_FIELDS.map((item) => (
            <div key={item.label} className="saved-field-card">
              <Text variant="body-sm/semibold">{item.label}</Text>
              <Text variant="body-sm/normal" color="text-muted">
                {item.detail}
              </Text>
            </div>
          ))}
        </div>
      </Section>

      <Section title="How it works">
        <ol className="steps-grid">
          <li className="step-card">
            <span className="step-number">1</span>
            <Text variant="body-md/semibold">Sign in with Discord</Text>
            <Text variant="body-sm/normal" color="text-muted">
              Uses Discord OAuth2 (<code>identify</code> and <code>guilds</code> only). The OAuth tokens are thrown away
              right after login and your browser gets a single HttpOnly session cookie.
            </Text>
          </li>
          <li className="step-card">
            <span className="step-number">2</span>
            <Text variant="body-md/semibold">Save and preview locally</Text>
            <Text variant="body-sm/normal" color="text-muted">
              Manage snapshots, import or export share bundles, save browser-only drafts, or test looks in the{" "}
              <Link to="/demo">local demo</Link> without connecting a user token.
            </Text>
          </li>
          <li className="step-card">
            <span className="step-number">3</span>
            <Text variant="body-md/semibold">Sync when you want</Text>
            <Text variant="body-sm/normal" color="text-muted">
              If you add your Discord user token on the Account page, you can pull your live profile and apply saved
              looks globally or per server. If your live look is unsaved, it offers to back it up first.
            </Text>
          </li>
        </ol>
      </Section>

      <section className="panel landing-trust" aria-labelledby="trust-heading">
        <div className="landing-trust-head">
          <ShieldLockIcon size="sm" aria-hidden="true" />
          <h2 id="trust-heading" className="section-title">Security, privacy &amp; Discord&apos;s Terms of Service</h2>
        </div>
        <Text variant="body-sm/normal" color="text-muted">
          If you choose to add a Discord user token, the server checks that it belongs to the same Discord account you
          signed in with, encrypts it at rest with <a href="https://en.wikipedia.org/wiki/Galois/Counter_Mode" target="_blank" rel="noreferrer">AES-256-GCM</a>, and never logs it or sends it back to the browser. The
          backend never opens a Discord gateway connection and only sends HTTPS requests when you click refresh, save,
          or apply.
        </Text>
        <Text variant="body-sm/normal" color="text-muted">
          Because Discord does not offer an official OAuth2 API for editing profiles, automating a regular user account
          goes against Discord&apos;s Terms of Service and carries a risk of account warnings, locks, or a ban. Adding
          a token is optional, and you can remove it, export your data, or delete your account anytime.
        </Text>
        <Stack direction="horizontal" gap={12} wrap>
          <Link to="/about">How tokens &amp; data are handled</Link>
          <SourceCodeLink />
          <Link to="/privacy">Privacy Policy</Link>
          <Link to="/terms">Terms of Service</Link>
        </Stack>
      </section>
    </section>
  );
}

function SignedInHome({ data, displayName }: { data: SessionState; displayName: string }) {
  const catalog = useCatalog();
  const profiles = useQuery({ queryKey: keys.profiles, queryFn: api.profiles });
  const current = useQuery({
    queryKey: keys.current,
    queryFn: api.current,
    enabled: data.discord_connected,
  });
  const servers = useQuery({
    queryKey: keys.servers,
    queryFn: api.servers,
    enabled: data.discord_connected,
  });

  const savedList = profiles.data ?? [];
  const activeProfile = savedList.find((p) => p.is_applied) ?? null;
  const serverList = servers.data ?? [];
  const serversWithLayouts = serverList.filter((s) => s.layout_count > 0);
  const totalLayouts = serversWithLayouts.reduce((sum, s) => sum + s.layout_count, 0);
  const maxGlobal = catalog.data?.max_global_profiles ?? 0;

  return (
    <Page title={`Welcome back, ${displayName}`}>
      {!data.discord_connected && (
        <InlineNotice
          type="warning"
          title="Discord user token not connected"
          message="Add your Discord user token on the Account page to read, edit and apply live profiles."
        />
      )}
      {data.token_status === "invalid" && (
        <InlineNotice
          type="critical"
          title="Your stored Discord token was rejected"
          message="Discord rejected your saved token. Update or remove it on the Account page."
        />
      )}
      {data.token_status === "undecryptable" && (
        <InlineNotice
          type="critical"
          title="Your stored Discord token couldn't be decrypted"
          message="Re-enter your token on the Account page to reconnect."
        />
      )}

      <div className="stat-grid">
        <div className="stat-card">
          <Text variant="body-xs/medium" color="text-muted">
            Saved profiles
          </Text>
          <Text variant="heading-xl/semibold">{data.profile_count}</Text>
          {maxGlobal > 0 && (
            <Text variant="body-xs/normal" color="text-muted">
              of {maxGlobal} global limit
            </Text>
          )}
        </div>
        <div className="stat-card">
          <Text variant="body-xs/medium" color="text-muted">
            Server layouts
          </Text>
          <Text variant="heading-xl/semibold">{servers.isPending && data.discord_connected ? "…" : totalLayouts}</Text>
          <Text variant="body-xs/normal" color="text-muted">
            {serversWithLayouts.length === 0
              ? "None saved yet"
              : `across ${serversWithLayouts.length} ${serversWithLayouts.length === 1 ? "server" : "servers"}`}
          </Text>
        </div>
        <div className="stat-card">
          <Text variant="body-xs/medium" color="text-muted">
            Applied snapshot
          </Text>
          <Text variant="heading-md/semibold">{activeProfile ? activeProfile.name : "None"}</Text>
          <Text variant="body-xs/normal" color="text-muted">
            {activeProfile ? `Updated ${formatDate(activeProfile.updated_at)}` : "Apply one from Saved profiles"}
          </Text>
        </div>
        <div className="stat-card">
          <Text variant="body-xs/medium" color="text-muted">
            Discord connection
          </Text>
          <Text variant="heading-md/semibold">{data.discord_connected ? "Connected" : "Not connected"}</Text>
          <Text variant="body-xs/normal" color="text-muted">
            {data.discord_connected
              ? current.data !== undefined
                ? current.data.capabilities.premium
                : "Checking account…"
              : "Add token on Account page"}
          </Text>
        </div>
      </div>

      <div className="home-grid">
        <Section
          title="Current Discord profile"
          description={data.discord_connected ? "Your live global profile on Discord right now." : undefined}
        >
          {!data.discord_connected ? (
            <Stack gap={12}>
              <Text variant="body-sm/normal" color="text-muted">
                Connect your Discord user token on the Account page to see and edit your live profile here.
              </Text>
              <div>
                <LinkButton to="/account" text="Go to Account settings" variant="primary" />
              </div>
            </Stack>
          ) : current.isPending ? (
            <Loading label="Loading live profile…" />
          ) : current.isError ? (
            <InlineNotice type="critical" message="Couldn't load your live Discord profile right now." />
          ) : (
            <Stack gap={12}>
              <ProfileCard look={current.data.look} />
              <Stack direction="horizontal" gap={8} wrap>
                <LinkButton to="/current" text="Edit current profile" variant="primary" />
                <LinkButton to="/profiles" icon={SaveIcon} text="Save as snapshot" />
              </Stack>
            </Stack>
          )}
        </Section>

        <Stack gap={20}>
          <Section title="Recent saved profiles">
            {profiles.isPending ? (
              <Loading label="Loading snapshots…" />
            ) : savedList.length === 0 ? (
              <Text variant="body-sm/normal" color="text-muted">
                You haven&apos;t saved any profile snapshots yet.
              </Text>
            ) : (
              <ul className="session-list">
                {savedList.slice(0, 4).map((profile) => (
                  <li key={profile.id} className="session-row">
                    <div>
                      <Text variant="body-sm/semibold">
                        {profile.name} {profile.is_applied && <span className="tag-pill">Applied</span>}
                      </Text>
                      <Text variant="body-xs/normal" color="text-muted">
                        Updated {formatDate(profile.updated_at)}
                      </Text>
                    </div>
                    <LinkButton to={`/profiles/${profile.id}`} text="Open" />
                  </li>
                ))}
              </ul>
            )}
            <Stack direction="horizontal" gap={8} wrap>
              <LinkButton to="/profiles" text="All saved profiles" />
              <LinkButton to="/profiles/import" text="Import share file" />
            </Stack>
          </Section>

          {data.discord_connected && (
            <Section title="Servers with saved layouts">
              {servers.isPending ? (
                <Loading label="Loading servers…" />
              ) : serversWithLayouts.length === 0 ? (
                <Text variant="body-sm/normal" color="text-muted">
                  No per-server layouts saved yet. Pick a server to create one.
                </Text>
              ) : (
                <ul className="session-list">
                  {serversWithLayouts.slice(0, 5).map((server) => (
                    <li key={server.id} className="session-row">
                      <Link to={`/servers/${server.id}`} className="home-server-link">
                        {server.icon_url ? (
                          <img src={server.icon_url} alt="" className="sidebar-server-icon" width={24} height={24} />
                        ) : (
                          <span className="sidebar-server-icon sidebar-server-fallback">
                            {server.name.slice(0, 1).toUpperCase()}
                          </span>
                        )}
                        <div>
                          <Text variant="body-sm/semibold">{server.name}</Text>
                          <Text variant="body-xs/normal" color="text-muted">
                            {server.layout_count} saved {server.layout_count === 1 ? "layout" : "layouts"}
                          </Text>
                        </div>
                      </Link>
                      <LinkButton to={`/servers/${server.id}`} text="Open" />
                    </li>
                  ))}
                </ul>
              )}
              <div>
                <LinkButton to="/servers" text="Browse all servers" />
              </div>
            </Section>
          )}
        </Stack>
      </div>

      <Section title="Quick actions">
        <Stack direction="horizontal" gap={8} wrap>
          <LinkButton to="/current" text="Edit current profile" variant="primary" />
          <LinkButton to="/profiles" text="Saved profiles" />
          <LinkButton to="/profiles/import" text="Import share file" />
          <LinkButton to="/servers" text="Per-server profiles" />
          <LinkButton to="/account" text="Account settings" />
        </Stack>
      </Section>
    </Page>
  );
}
