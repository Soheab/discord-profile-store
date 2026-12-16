import {
  CheckmarkSmallIcon,
  FolderIcon,
  RefreshIcon,
  SaveIcon,
  ServerIcon,
  TrashIcon,
  UserCircleIcon,
} from "@discord-mana/icons";
import { Button, InlineNotice, Select, Stack, Text, TextArea, TextInput } from "@discord-mana/components";
import { useMemo, useState } from "react";

import { appPath } from "../api/client.ts";
import { useSession } from "../api/hooks.ts";
import type { BadgeOption, Look, TypingIndicatorInput } from "../api/schema.ts";
import { ProfileCard } from "../components/ProfileCard.tsx";
import {
  ConceptsPanel,
  PendingChangesPanel,
  type PendingChange,
  PreviewCard,
  formatThemeColors,
  shortValue,
  useLocalConcepts,
} from "../components/drafts.tsx";
import {
  BadgeEditor,
  ImageInput,
  StyleEditor,
  SurpriseColorButton,
  ThemeColorsEditor,
  TypingEditor,
  badgeSettings,
} from "../components/editors.tsx";
import { LinkButton, Page, Section, formatDate } from "../components/ui.tsx";
import {
  DEFAULT_DEMO_PRESET,
  DEMO_BADGES,
  DEMO_FRAMES,
  DEMO_NAMEPLATES,
  DEMO_PRESETS,
  DEMO_RECENT_AVATARS,
  DEMO_SERVERS,
  DEMO_TAGS,
  type DemoSnapshot,
  diffLooks,
} from "../data/demoPresets.ts";

type DemoTab = "current" | "profiles" | "servers";

const isBuiltIn = (id: string) => DEMO_PRESETS.some((preset) => preset.id === id);

function describePending(applied: Look, draft: Look): PendingChange[] {
  const list: PendingChange[] = [];
  if (applied.global_name !== draft.global_name) {
    list.push({ key: "global_name", label: "Display name", from: shortValue(applied.global_name), to: shortValue(draft.global_name) });
  }
  if (applied.pronouns !== draft.pronouns) {
    list.push({ key: "pronouns", label: "Pronouns", from: shortValue(applied.pronouns), to: shortValue(draft.pronouns) });
  }
  if (applied.bio !== draft.bio) {
    list.push({ key: "bio", label: "About me", from: shortValue(applied.bio), to: shortValue(draft.bio) });
  }
  if (applied.note !== draft.note) {
    list.push({ key: "note", label: "Note", from: shortValue(applied.note), to: shortValue(draft.note) });
  }
  if (applied.accent_color !== draft.accent_color) {
    list.push({ key: "accent_color", label: "Banner colour", from: shortValue(applied.accent_color), to: shortValue(draft.accent_color) });
  }
  if (applied.avatar_url !== draft.avatar_url) {
    list.push({
      key: "avatar_url",
      label: "Avatar",
      from: applied.avatar_url === null ? "None" : "Current",
      to: draft.avatar_url === null ? "Removed" : "Updated",
    });
  }
  if (applied.banner_url !== draft.banner_url) {
    list.push({
      key: "banner_url",
      label: "Banner",
      from: applied.banner_url === null ? "None" : "Current",
      to: draft.banner_url === null ? "Removed" : "Updated",
    });
  }
  if (formatThemeColors(applied.theme_colors) !== formatThemeColors(draft.theme_colors)) {
    list.push({
      key: "theme_colors",
      label: "Profile theme",
      from: formatThemeColors(applied.theme_colors),
      to: formatThemeColors(draft.theme_colors),
    });
  }
  if (JSON.stringify(applied.display_name) !== JSON.stringify(draft.display_name)) {
    list.push({ key: "display_name", label: "Display name style", from: "Current style", to: "Updated style" });
  }
  if ((applied.nameplate?.sku_id ?? null) !== (draft.nameplate?.sku_id ?? null)) {
    list.push({
      key: "nameplate",
      label: "Nameplate",
      from: shortValue(applied.nameplate?.label),
      to: shortValue(draft.nameplate?.label),
    });
  }
  if (applied.profile_frame_sku_id !== draft.profile_frame_sku_id) {
    list.push({
      key: "profile_frame_sku_id",
      label: "Profile frame",
      from: shortValue(applied.profile_frame_sku_id),
      to: shortValue(draft.profile_frame_sku_id),
    });
  }
  if ((applied.tag?.guild_id ?? null) !== (draft.tag?.guild_id ?? null)) {
    list.push({
      key: "tag",
      label: "Server tag",
      from: shortValue(applied.tag?.text),
      to: shortValue(draft.tag?.text),
    });
  }
  if (JSON.stringify(applied.typing_indicator) !== JSON.stringify(draft.typing_indicator)) {
    list.push({
      key: "typing_indicator",
      label: "Typing indicator",
      from: applied.typing_indicator === null ? "Default" : "Custom",
      to: draft.typing_indicator === null ? "Default" : "Custom",
    });
  }
  if (JSON.stringify(applied.badge_settings) !== JSON.stringify(draft.badge_settings)) {
    list.push({ key: "badge_settings", label: "Badges", from: "Current order", to: "Updated order" });
  }
  return list;
}

export function DemoPage() {
  const session = useSession();
  const signedIn = session.data?.user !== null && session.data?.user !== undefined;

  const [tab, setTab] = useState<DemoTab>("current");
  const [activeServerId, setActiveServerId] = useState<string>(DEMO_SERVERS[0]?.id ?? "game-night");
  const [snapshots, setSnapshots] = useState<DemoSnapshot[]>(DEMO_PRESETS);
  const [appliedGlobalId, setAppliedGlobalId] = useState<string>(DEFAULT_DEMO_PRESET.id);
  const [appliedGlobalLook, setAppliedGlobalLook] = useState<Look>(DEFAULT_DEMO_PRESET.look);
  const [serverLooks, setServerLooks] = useState<Record<string, Look>>(() =>
    Object.fromEntries(DEMO_SERVERS.map((server) => [server.id, server.look])),
  );

  const [draft, setDraft] = useState<Look>(DEFAULT_DEMO_PRESET.look);
  const [badges, setBadges] = useState<BadgeOption[]>(DEMO_BADGES);
  const [resetEpoch, setResetEpoch] = useState(0);
  const [saveAs, setSaveAs] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const { concepts, saveConcept, deleteConcept, storageError } = useLocalConcepts<Look>("profile-store-demo-concepts");

  const activeServer = tab === "servers" ? (DEMO_SERVERS.find((s) => s.id === activeServerId) ?? null) : null;
  const baseLook = activeServer === null ? appliedGlobalLook : (serverLooks[activeServer.id] ?? activeServer.look);
  const pendingChanges = useMemo(() => describePending(baseLook, draft), [baseLook, draft]);
  const pending = pendingChanges.length > 0;

  const switchTab = (nextTab: DemoTab, serverId?: string) => {
    setTab(nextTab);
    setStatusMessage(null);
    if (nextTab === "current") {
      setDraft(appliedGlobalLook);
      setResetEpoch((n) => n + 1);
    } else if (nextTab === "servers") {
      const targetId = serverId ?? activeServerId;
      setActiveServerId(targetId);
      const targetLook = serverLooks[targetId] ?? DEMO_SERVERS.find((s) => s.id === targetId)?.look ?? DEFAULT_DEMO_PRESET.look;
      setDraft(targetLook);
      setResetEpoch((n) => n + 1);
    }
  };

  const updateDraft = (patch: Partial<Look>) => {
    setDraft((current) => ({ ...current, ...patch }));
    setStatusMessage(null);
  };

  const revertField = (key: string) => {
    setDraft((current) => {
      switch (key) {
        case "global_name": return { ...current, global_name: baseLook.global_name };
        case "pronouns": return { ...current, pronouns: baseLook.pronouns };
        case "bio": return { ...current, bio: baseLook.bio };
        case "note": return { ...current, note: baseLook.note };
        case "accent_color": return { ...current, accent_color: baseLook.accent_color };
        case "avatar_url": return { ...current, avatar_url: baseLook.avatar_url };
        case "banner_url": return { ...current, banner_url: baseLook.banner_url };
        case "theme_colors": return { ...current, theme_colors: baseLook.theme_colors };
        case "display_name": return { ...current, display_name: baseLook.display_name };
        case "nameplate": return { ...current, nameplate: baseLook.nameplate };
        case "profile_frame_sku_id": return { ...current, profile_frame_sku_id: baseLook.profile_frame_sku_id };
        case "tag": return { ...current, tag: baseLook.tag };
        case "typing_indicator": return { ...current, typing_indicator: baseLook.typing_indicator };
        case "badge_settings":
          setBadges(DEMO_BADGES);
          return { ...current, badge_settings: baseLook.badge_settings };
        default: return current;
      }
    });
    setResetEpoch((n) => n + 1);
  };

  const saveSnapshot = (name: string, lookToSave: Look) => {
    const trimmed = name.trim() || `Custom snapshot #${snapshots.length - DEMO_PRESETS.length + 1}`;
    const created: DemoSnapshot = {
      id: `custom-${Date.now()}`,
      name: trimmed,
      tagline: "Saved locally in this session",
      updatedAt: new Date().toISOString(),
      look: lookToSave,
    };
    setSnapshots((current) => [created, ...current]);
    return created;
  };

  const applyLocally = () => {
    if (activeServer === null) {
      setAppliedGlobalLook(draft);
      const matchingPreset = snapshots.find((s) => diffLooks(s.look, draft).length === 0);
      setAppliedGlobalId(matchingPreset?.id ?? "");
      if (saveAs.trim() !== "") {
        const saved = saveSnapshot(saveAs, draft);
        setAppliedGlobalId(saved.id);
        setSaveAs("");
        setStatusMessage(`Applied locally and saved snapshot "${saved.name}".`);
      } else {
        setStatusMessage("Applied locally to your demo global profile.");
      }
    } else {
      setServerLooks((current) => ({ ...current, [activeServer.id]: draft }));
      setStatusMessage(`Applied locally to your "${activeServer.name}" server profile.`);
    }
  };

  const applySnapshot = (snapshot: DemoSnapshot) => {
    setAppliedGlobalLook(snapshot.look);
    setAppliedGlobalId(snapshot.id);
    setDraft(snapshot.look);
    setStatusMessage(`Applied "${snapshot.name}" locally.`);
    setResetEpoch((n) => n + 1);
  };

  const loadSnapshotInEditor = (snapshot: DemoSnapshot) => {
    setTab("current");
    setDraft(snapshot.look);
    setStatusMessage(`Loaded "${snapshot.name}" into the editor. Review the diff and click Apply locally when ready.`);
    setResetEpoch((n) => n + 1);
  };

  const resetDemo = () => {
    setTab("current");
    setSnapshots(DEMO_PRESETS);
    setAppliedGlobalId(DEFAULT_DEMO_PRESET.id);
    setAppliedGlobalLook(DEFAULT_DEMO_PRESET.look);
    setServerLooks(Object.fromEntries(DEMO_SERVERS.map((server) => [server.id, server.look])));
    setDraft(DEFAULT_DEMO_PRESET.look);
    setBadges(DEMO_BADGES);
    setSaveAs("");
    setStatusMessage("Demo reset to default presets.");
    setResetEpoch((n) => n + 1);
  };

  return (
    <Page
      title="Interactive demo"
      actions={
        <>
          <Button variant="secondary" size="sm" icon={RefreshIcon} text="Reset demo" onClick={resetDemo} />
          {!signedIn ? (
            <a className="link-button link-button-primary" href={appPath("/auth/login")}>
              Log in with Discord
            </a>
          ) : (
            <LinkButton to="/current" text="Open my profile" variant="primary" />
          )}
        </>
      }
    >
      <InlineNotice
        type="info"
        title="Local sandbox"
        message="This is the same editor and snapshot manager used when signed in, running locally in your browser. Nothing is sent to Discord."
      />

      <div className="demo-scope-bar" role="tablist" aria-label="Demo views">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "current"}
          className={`demo-scope-tab${tab === "current" ? " is-active" : ""}`}
          onClick={() => switchTab("current")}
        >
          <UserCircleIcon size="xs" aria-hidden="true" /> Current profile
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "profiles"}
          className={`demo-scope-tab${tab === "profiles" ? " is-active" : ""}`}
          onClick={() => switchTab("profiles")}
        >
          <FolderIcon size="xs" aria-hidden="true" /> Saved profiles ({snapshots.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "servers"}
          className={`demo-scope-tab${tab === "servers" ? " is-active" : ""}`}
          onClick={() => switchTab("servers")}
        >
          <ServerIcon size="xs" aria-hidden="true" /> Servers ({DEMO_SERVERS.length})
        </button>
      </div>

      {tab === "profiles" ? (
        <Stack gap={16}>
          {statusMessage !== null && <InlineNotice type="success" message={statusMessage} />}
          <div className="card-grid">
            {snapshots.map((snapshot) => {
              const isApplied = appliedGlobalId === snapshot.id;
              return (
                <article
                  key={snapshot.id}
                  className={isApplied ? "panel snapshot-card snapshot-card-applied" : "panel snapshot-card"}
                >
                  <Stack gap={12}>
                    <div className="page-header">
                      <div>
                        <Text variant="heading-md/semibold">
                          {snapshot.name} {isApplied && <span className="tag-pill">Applied</span>}
                        </Text>
                        <Text variant="body-xs/normal" color="text-muted">
                          Updated {formatDate(snapshot.updatedAt)}
                        </Text>
                      </div>
                    </div>
                    <ProfileCard look={snapshot.look} title={snapshot.name} />
                    <Stack direction="horizontal" gap={8} wrap>
                      <Button
                        variant={isApplied ? "secondary" : "primary"}
                        size="sm"
                        icon={CheckmarkSmallIcon}
                        text={isApplied ? "Applied" : "Apply locally"}
                        disabled={isApplied}
                        onClick={() => applySnapshot(snapshot)}
                      />
                      <Button
                        variant="secondary"
                        size="sm"
                        text="Edit in sandbox"
                        onClick={() => loadSnapshotInEditor(snapshot)}
                      />
                      {!isBuiltIn(snapshot.id) && (
                        <Button
                          variant="critical-secondary"
                          size="sm"
                          icon={TrashIcon}
                          text="Delete"
                          onClick={() => {
                            setSnapshots((current) => current.filter((item) => item.id !== snapshot.id));
                            if (appliedGlobalId === snapshot.id) setAppliedGlobalId("");
                          }}
                        />
                      )}
                    </Stack>
                  </Stack>
                </article>
              );
            })}
          </div>
        </Stack>
      ) : (
        <Stack gap={16}>
          {tab === "servers" && (
            <div className="demo-scope-bar" role="tablist" aria-label="Demo servers">
              {DEMO_SERVERS.map((server) => (
                <button
                  key={server.id}
                  type="button"
                  role="tab"
                  aria-selected={activeServerId === server.id}
                  className={`demo-scope-tab${activeServerId === server.id ? " is-active" : ""}`}
                  onClick={() => switchTab("servers", server.id)}
                >
                  <span className="demo-server-dot" style={{ backgroundColor: server.accent }} aria-hidden="true">
                    {server.initials}
                  </span>
                  {server.name}
                </button>
              ))}
            </div>
          )}

          <div className="two-columns">
            <Stack gap={20}>
              <Section title="Basics">
                <TextInput
                  label={activeServer === null ? "Display name" : "Server nickname"}
                  value={draft.global_name ?? ""}
                  onChange={(value) => updateDraft({ global_name: value || null })}
                />
                <TextInput
                  label="Pronouns"
                  value={draft.pronouns ?? ""}
                  onChange={(value) => updateDraft({ pronouns: value || null })}
                />
                <TextArea
                  label="About me"
                  rows={4}
                  value={draft.bio ?? ""}
                  onChange={(value) => updateDraft({ bio: value || null })}
                />
                {activeServer === null && (
                  <TextInput
                    label="Personal note"
                    placeholder="Private note on your own profile"
                    value={draft.note ?? ""}
                    onChange={(value) => updateDraft({ note: value || null })}
                  />
                )}
              </Section>

              <Section
                collapsible
                title="Display name style"
                description="Font, effect, and gradient colours for your display name."
              >
                <StyleEditor
                  value={draft.display_name}
                  onChange={(next) =>
                    updateDraft({
                      display_name: {
                        font_id: next.font_id ?? null,
                        effect_id: next.effect_id ?? null,
                        colors: next.colors ?? [],
                      },
                    })
                  }
                />
              </Section>

              <Section collapsible title="Avatar" key={`avatar-${resetEpoch}`}>
                <ImageInput
                  label="Avatar"
                  current={draft.avatar_url}
                  onChange={(value) => {
                    if (value === undefined) updateDraft({ avatar_url: baseLook.avatar_url });
                    else updateDraft({ avatar_url: value });
                  }}
                />
                <div>
                  <Text variant="body-sm/medium">Recent avatars</Text>
                  <div className="recent-avatars">
                    {DEMO_RECENT_AVATARS.map((item) => (
                      <button
                        type="button"
                        key={item.id}
                        className={draft.avatar_url === item.url ? "recent-avatar selected" : "recent-avatar"}
                        aria-pressed={draft.avatar_url === item.url}
                        aria-label={item.label}
                        onClick={() => updateDraft({ avatar_url: item.url })}
                      >
                        <img src={item.url} alt="" width={48} height={48} />
                      </button>
                    ))}
                  </div>
                </div>
              </Section>

              <Section collapsible title="Banner" key={`banner-${resetEpoch}`}>
                <ImageInput
                  label="Banner"
                  current={draft.banner_url}
                  onChange={(value) => {
                    if (value === undefined) updateDraft({ banner_url: baseLook.banner_url });
                    else updateDraft({ banner_url: value });
                  }}
                />
                <label className="inline-field">
                  <span>Banner colour</span>
                  <input
                    type="color"
                    value={draft.accent_color ?? "#5865f2"}
                    onChange={(event) => updateDraft({ accent_color: event.target.value })}
                  />
                </label>
                <SurpriseColorButton onChange={(accent_color) => updateDraft({ accent_color })} />
              </Section>

              <Section
                collapsible
                title="Profile theme colours"
                description="Primary and accent colours for your profile card."
              >
                <ThemeColorsEditor
                  value={draft.theme_colors}
                  onChange={(theme_colors) => updateDraft({ theme_colors })}
                />
              </Section>

              <Section collapsible title="Nameplate">
                <Select
                  hideLabel
                  label="Nameplate"
                  selectionMode="single"
                  clearable
                  placeholder="None"
                  options={DEMO_NAMEPLATES.map((item) => ({ id: item.sku_id, label: item.label, value: item.sku_id }))}
                  value={draft.nameplate?.sku_id ?? null}
                  onSelectionChange={(sku) => {
                    const picked = DEMO_NAMEPLATES.find((item) => item.sku_id === sku);
                    updateDraft({
                      nameplate:
                        picked === undefined
                          ? null
                          : { sku_id: picked.sku_id, asset: null, label: picked.label, palette: picked.palette, expires_at: null },
                    });
                  }}
                />
              </Section>

              <Section collapsible title="Profile frame">
                <Select
                  hideLabel
                  label="Profile frame"
                  selectionMode="single"
                  clearable
                  placeholder="None"
                  options={DEMO_FRAMES.map((item) => ({ id: item.sku_id, label: item.label, value: item.sku_id }))}
                  value={draft.profile_frame_sku_id}
                  onSelectionChange={(sku) => updateDraft({ profile_frame_sku_id: sku ?? null })}
                />
              </Section>

              {activeServer === null && (
                <>
                  <Section collapsible title="Server tag">
                    <Select
                      label="Tag"
                      selectionMode="single"
                      clearable
                      placeholder="No tag"
                      options={DEMO_TAGS.map((item) => ({ id: item.id, label: `${item.tag} · ${item.name}`, value: item.id }))}
                      value={draft.tag?.guild_id ?? null}
                      onSelectionChange={(guildId) => {
                        const picked = DEMO_TAGS.find((item) => item.id === guildId);
                        updateDraft({
                          tag: picked === undefined ? null : { guild_id: picked.id, text: picked.tag, badge_url: null },
                        });
                      }}
                    />
                  </Section>

                  <Section
                    collapsible
                    title="Typing indicator"
                    description="Choose up to three emojis, an animation, and a suggestion."
                  >
                    <TypingEditor
                      key={`typing-${resetEpoch}`}
                      value={draft.typing_indicator as TypingIndicatorInput | null}
                      onChange={(typing_indicator) =>
                        updateDraft({ typing_indicator: typing_indicator as Record<string, unknown> | null })
                      }
                    />
                  </Section>

                  <Section
                    collapsible
                    title="Badges"
                    description="Drag to reorder badges or hide the ones you don't want shown."
                  >
                    <BadgeEditor
                      badges={badges}
                      onChange={(next) => {
                        setBadges(next);
                        updateDraft({ badge_settings: badgeSettings(next) as Record<string, unknown> });
                      }}
                    />
                  </Section>
                </>
              )}
            </Stack>

            <aside className="sticky">
              <Stack gap={16}>
                <PreviewCard base={baseLook} preview={draft} pending={pending} />
                <PendingChangesPanel changes={pendingChanges} onRevert={revertField} />
                <Section title="Save">
                  {activeServer === null && (
                    <TextInput
                      label={pending ? "Also save as a snapshot (optional)" : "Save current profile as a snapshot"}
                      placeholder="Snapshot name"
                      maxLength={100}
                      value={saveAs}
                      onChange={setSaveAs}
                    />
                  )}
                  <Stack direction="horizontal" gap={8} wrap>
                    {pending ? (
                      <>
                        <Button icon={CheckmarkSmallIcon} text="Apply locally" onClick={applyLocally} />
                        <Button
                          variant="secondary"
                          icon={TrashIcon}
                          text="Discard"
                          onClick={() => {
                            setDraft(baseLook);
                            setBadges(DEMO_BADGES);
                            setStatusMessage(null);
                            setResetEpoch((n) => n + 1);
                          }}
                        />
                      </>
                    ) : activeServer === null ? (
                      <Button
                        icon={SaveIcon}
                        text="Save as snapshot"
                        disabled={saveAs.trim() === ""}
                        onClick={() => {
                          const saved = saveSnapshot(saveAs, draft);
                          setSaveAs("");
                          setStatusMessage(`Saved "${saved.name}" to demo snapshots.`);
                        }}
                      />
                    ) : (
                      <Text variant="body-xs/normal" color="text-muted">
                        Edit any field to test applying a per-server profile.
                      </Text>
                    )}
                  </Stack>
                  {statusMessage !== null && <InlineNotice type="success" message={statusMessage} />}
                </Section>
                <ConceptsPanel
                  concepts={concepts}
                  pending={pending}
                  storageError={storageError}
                  onSaveConcept={(name) => saveConcept(name, draft, pendingChanges.length)}
                  onLoadConcept={(concept) => {
                    setDraft(concept.edit);
                    setResetEpoch((n) => n + 1);
                  }}
                  onDeleteConcept={deleteConcept}
                />
              </Stack>
            </aside>
          </div>
        </Stack>
      )}
    </Page>
  );
}
