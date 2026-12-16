import { CheckmarkSmallIcon, SaveIcon, TrashIcon } from "@discord-mana/icons";
import { Button, InlineNotice, Select, Stack, Text, TextArea, TextInput } from "@discord-mana/components";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { ApiError, api, errorMessage } from "../api/client.ts";
import { keys, useSession } from "../api/hooks.ts";
import type { ApplyResult, LayoutView, Look, MemberEdit, ServerDetail } from "../api/schema.ts";
import {
  ConceptsPanel,
  LeaveGuardModal,
  PendingChangesPanel,
  type PendingChange,
  PreviewCard,
  formatThemeColors,
  mergePreviewLook,
  shortValue,
  useLocalConcepts,
  useUnsavedGuard,
} from "../components/drafts.tsx";
import { ImageInput, StyleEditor, SurpriseColorButton, ThemeColorsEditor, collectibleOption, profileEffectOption } from "../components/editors.tsx";
import { ProfileCard } from "../components/ProfileCard.tsx";
import { ConfirmButton, ErrorNotice, LinkButton, Loading, Page, Section, formatDate } from "../components/ui.tsx";

export function ServerPage() {
  const { guildId } = useParams();
  const session = useSession();
  const connected = session.data?.discord_connected === true;
  const [refreshCount, setRefreshCount] = useState(0);

  const server = useQuery({
    queryKey: [...keys.server(guildId ?? ""), refreshCount],
    queryFn: () => api.server(guildId ?? "", refreshCount > 0),
    enabled: connected && guildId !== undefined && /^\d+$/.test(guildId),
  });

  if (guildId === undefined || !/^\d+$/.test(guildId)) {
    return (
      <Page title="Server not found">
        <InlineNotice type="critical" message="Invalid server ID." />
        <LinkButton to="/servers" text="Back to servers" />
      </Page>
    );
  }

  if (!connected) {
    return (
      <Page title="Server profile">
        <InlineNotice
          type="info"
          message={
            <>
              Connect your Discord account on the <Link to="/account">Account</Link> page to edit server profiles.
            </>
          }
        />
      </Page>
    );
  }

  if (server.isPending) {
    return <Loading />;
  }

  if (server.isError) {
    if (server.error instanceof ApiError && server.error.status === 403) {
      return (
        <Page title="Server profile" actions={<LinkButton to="/servers" text="All servers" />}>
          <InlineNotice type="warning" title="Nitro required" message={server.error.message} />
        </Page>
      );
    }
    return <ErrorNotice error={server.error} onRetry={() => void server.refetch()} />;
  }

  return (
    <ServerEditor
      detail={server.data}
      onReload={() => setRefreshCount((c) => c + 1)}
      key={JSON.stringify(server.data.look) + String(server.data.nick ?? "")}
    />
  );
}

const pickOr = (value: string | null | undefined, fallback: string | null) => (value === undefined ? fallback : value);

function withGlobalFallback(serverLook: Look, nick: string | null, globalLook: Look | undefined): Look {
  if (globalLook === undefined) {
    return { ...serverLook, global_name: nick ?? serverLook.global_name };
  }
  const hasServerStyle =
    serverLook.display_name.font_id !== null ||
    serverLook.display_name.effect_id !== null ||
    serverLook.display_name.colors.length > 0;
  return {
    ...globalLook,
    global_name: nick ?? serverLook.global_name ?? globalLook.global_name,
    avatar_url: serverLook.avatar_url ?? globalLook.avatar_url,
    banner_url: serverLook.banner_url ?? globalLook.banner_url,
    avatar_decoration_url: serverLook.avatar_decoration_url ?? globalLook.avatar_decoration_url,
    avatar_decoration_sku_id: serverLook.avatar_decoration_sku_id ?? globalLook.avatar_decoration_sku_id,
    accent_color: serverLook.accent_color ?? globalLook.accent_color,
    theme_colors: serverLook.theme_colors ?? globalLook.theme_colors,
    bio: serverLook.bio ?? globalLook.bio,
    pronouns: serverLook.pronouns ?? globalLook.pronouns,
    nameplate: serverLook.nameplate ?? globalLook.nameplate,
    display_name: hasServerStyle ? serverLook.display_name : globalLook.display_name,
    profile_effect_id: serverLook.profile_effect_id ?? globalLook.profile_effect_id,
    profile_frame_sku_id: serverLook.profile_frame_sku_id ?? globalLook.profile_frame_sku_id,
  };
}

function describeMemberChanges(edit: MemberEdit, detail: ServerDetail): PendingChange[] {
  const look = detail.look;
  const list: PendingChange[] = [];
  if (edit.nick !== undefined) {
    list.push({ key: "nick", label: "Server nickname", from: shortValue(detail.nick), to: shortValue(edit.nick) });
  }
  if (edit.pronouns !== undefined) {
    list.push({ key: "pronouns", label: "Server pronouns", from: shortValue(look.pronouns), to: shortValue(edit.pronouns) });
  }
  if (edit.bio !== undefined) {
    list.push({ key: "bio", label: "Server bio", from: shortValue(look.bio), to: shortValue(edit.bio) });
  }
  if (edit.accent_color !== undefined) {
    list.push({ key: "accent_color", label: "Banner colour", from: shortValue(look.accent_color), to: shortValue(edit.accent_color) });
  }
  if (edit.avatar !== undefined) {
    list.push({ key: "avatar", label: "Server avatar", from: look.avatar_url === null ? "None" : "Current", to: edit.avatar === null ? "Removed" : "New upload" });
  }
  if (edit.banner !== undefined) {
    list.push({ key: "banner", label: "Server banner", from: look.banner_url === null ? "None" : "Current", to: edit.banner === null ? "Removed" : "New upload" });
  }
  if (edit.display_name !== undefined) {
    list.push({ key: "display_name", label: "Display name style", from: "Current style", to: "Updated style" });
  }
  if (edit.avatar_decoration_sku_id !== undefined) {
    list.push({ key: "avatar_decoration_sku_id", label: "Avatar decoration", from: shortValue(look.avatar_decoration_sku_id), to: shortValue(edit.avatar_decoration_sku_id) });
  }
  if (edit.nameplate_sku_id !== undefined) {
    list.push({ key: "nameplate_sku_id", label: "Nameplate", from: shortValue(look.nameplate?.label ?? look.nameplate?.sku_id), to: shortValue(edit.nameplate_sku_id) });
  }
  if (edit.profile_effect_id !== undefined) {
    list.push({ key: "profile_effect_id", label: "Profile effect", from: shortValue(look.profile_effect_id), to: shortValue(edit.profile_effect_id) });
  }
  if (edit.profile_frame_sku_id !== undefined) {
    list.push({ key: "profile_frame_sku_id", label: "Profile frame", from: shortValue(look.profile_frame_sku_id), to: shortValue(edit.profile_frame_sku_id) });
  }
  if (edit.theme_colors !== undefined) {
    list.push({
      key: "theme_colors",
      label: "Theme colours",
      from: formatThemeColors(look.theme_colors),
      to: formatThemeColors(edit.theme_colors),
    });
  }
  return list;
}

function ServerEditor({ detail, onReload }: { detail: ServerDetail; onReload: () => void }) {
  const client = useQueryClient();
  const guildId = detail.guild.id;
  const options = useQuery({ queryKey: keys.currentOptions, queryFn: api.currentOptions });
  const current = useQuery({ queryKey: keys.current, queryFn: api.current });
  const profiles = useQuery({ queryKey: keys.profiles, queryFn: api.profiles });

  const [edit, setEdit] = useState<MemberEdit>({});
  const [resetEpoch, setResetEpoch] = useState(0);
  const [layoutName, setLayoutName] = useState("");
  const [draftLayoutName, setDraftLayoutName] = useState("");
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(null);
  const [globalApplyResult, setGlobalApplyResult] = useState<ApplyResult | null>(null);
  const [globalExcluded, setGlobalExcluded] = useState<string[]>([]);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const look = detail.look;
  const set = (patch: Partial<MemberEdit>) => {
    setStatusMessage(null);
    setEdit((previous) => ({ ...previous, ...patch }));
  };
  const pendingChanges = describeMemberChanges(edit, detail);
  const pending = pendingChanges.length > 0;

  const { concepts, saveConcept, deleteConcept, storageError } = useLocalConcepts<MemberEdit>(
    `profile-store:concepts:server:${guildId}`,
  );
  const blocker = useUnsavedGuard(pending);

  const discardAll = () => {
    setEdit({});
    setResetEpoch((n) => n + 1);
  };

  const hasOverrides =
    detail.nick !== null ||
    look.bio !== null ||
    look.pronouns !== null ||
    look.accent_color !== null ||
    look.avatar_url !== null ||
    look.banner_url !== null ||
    look.avatar_decoration_sku_id !== null ||
    look.nameplate !== null ||
    look.profile_effect_id !== null ||
    look.profile_frame_sku_id !== null ||
    (look.theme_colors !== null && look.theme_colors.length > 0) ||
    look.display_name.font_id !== null ||
    look.display_name.effect_id !== null ||
    look.display_name.colors.length > 0;

  const resetToDefault = () => {
    const patch: MemberEdit = {};
    if (detail.nick !== null) {
      patch.nick = null;
    }
    if (look.bio !== null) {
      patch.bio = null;
    }
    if (look.pronouns !== null) {
      patch.pronouns = null;
    }
    if (look.accent_color !== null) {
      patch.accent_color = null;
    }
    if (look.avatar_url !== null) {
      patch.avatar = null;
    }
    if (look.banner_url !== null) {
      patch.banner = null;
    }
    if (look.avatar_decoration_sku_id !== null) {
      patch.avatar_decoration_sku_id = null;
    }
    if (look.nameplate !== null) {
      patch.nameplate_sku_id = null;
    }
    if (look.profile_effect_id !== null) {
      patch.profile_effect_id = null;
    }
    if (look.profile_frame_sku_id !== null) {
      patch.profile_frame_sku_id = null;
    }
    if (look.theme_colors !== null && look.theme_colors.length > 0) {
      patch.theme_colors = null;
    }
    if (
      look.display_name.font_id !== null ||
      look.display_name.effect_id !== null ||
      look.display_name.colors.length > 0
    ) {
      patch.display_name = { font_id: null, effect_id: null, colors: [] };
    }
    setStatusMessage(null);
    setEdit(patch);
    setResetEpoch((n) => n + 1);
  };

  const revertField = (key: string) => {
    setEdit((prev) => {
      const next = { ...prev };
      delete next[key as keyof MemberEdit];
      return next;
    });
    if (key === "avatar" || key === "banner") {
      setResetEpoch((n) => n + 1);
    }
  };

  const refreshServer = async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: keys.server(guildId) }),
      client.invalidateQueries({ queryKey: keys.servers }),
    ]);
  };

  const saveEdit = useMutation({
    mutationFn: () => api.editServer(guildId, edit),
    onSuccess: async () => {
      setEdit({});
      setResetEpoch((n) => n + 1);
      setStatusMessage("Updated your server profile on Discord.");
      await refreshServer();
    },
  });

  const saveLayout = useMutation({
    mutationFn: () => api.saveLayout(guildId, { name: layoutName.trim() }),
    onSuccess: async () => {
      setLayoutName("");
      setStatusMessage("Saved current server profile as a layout.");
      await refreshServer();
    },
  });

  const saveDraftLayout = useMutation({
    mutationFn: () => api.saveLayout(guildId, { ...edit, name: draftLayoutName.trim() }),
    onSuccess: async () => {
      setDraftLayoutName("");
      setEdit({});
      setResetEpoch((n) => n + 1);
      setStatusMessage("Saved server layout without applying it to Discord.");
      await refreshServer();
    },
  });

  const applyGlobal = useMutation({
    mutationFn: ({ profileId, exclude }: { profileId: number; exclude: string[] }) =>
      api.applyProfileToServer(guildId, profileId, exclude),
    onSuccess: async (data) => {
      setGlobalApplyResult(data);
      if (data.applied) {
        setGlobalExcluded([]);
        setStatusMessage("Applied global snapshot fields to this server.");
        await refreshServer();
      }
    },
  });

  return (
    <Page
      title={detail.guild.name}
      actions={
        <>
          <Button variant="secondary" text="Reload from Discord" onClick={onReload} />
          <LinkButton to="/servers" text="All servers" />
        </>
      }
    >
      {statusMessage !== null && <InlineNotice type="success" message={statusMessage} />}

      <LeaveGuardModal
        blocker={blocker}
        changeCount={pendingChanges.length}
        storageError={storageError}
        onSaveConceptAndLeave={(name) => {
          const ok = saveConcept(name, edit, pendingChanges.length);
          if (ok) {
            discardAll();
          }
          return ok;
        }}
        onDiscardAndLeave={discardAll}
      />

      <div className="two-columns">
        <Stack gap={24}>
          <Section collapsible title="Server nickname">
            <TextInput
              hideLabel
              label="Server nickname"
              maxLength={32}
              value={edit.nick === undefined ? (detail.nick ?? "") : (edit.nick ?? "")}
              onChange={(value) => set({ nick: value === "" ? null : value })}
            />
            <h3 className="field-group-title">Display name style</h3>
            <StyleEditor
              value={
                edit.display_name ?? {
                  font_id: look.display_name.font_id,
                  effect_id: look.display_name.effect_id,
                  colors: look.display_name.colors,
                }
              }
              onChange={(display_name) => set({ display_name })}
            />
          </Section>
          <Section collapsible title="Server pronouns">
            <TextInput
              hideLabel
              label="Server pronouns"
              maxLength={40}
              value={edit.pronouns === undefined ? (look.pronouns ?? "") : (edit.pronouns ?? "")}
              onChange={(value) => set({ pronouns: value === "" ? null : value })}
            />
          </Section>
          <Section collapsible title="Server bio">
            <TextArea
              hideLabel
              rows={4}
              label="Server bio"
              maxLength={190}
              showRemainingCharacterCount
              value={edit.bio === undefined ? (look.bio ?? "") : (edit.bio ?? "")}
              onChange={(value) => set({ bio: value === "" ? null : value })}
            />
          </Section>

          <Section collapsible title="Server avatar" key={`avatar-${resetEpoch}`}>
            <ImageInput
              label="Server avatar"
              current={look.avatar_url}
              onChange={(avatar) =>
                setEdit((prev) => {
                  const next = { ...prev };
                  delete next.avatar;
                  return avatar === undefined ? next : { ...next, avatar };
                })
              }
            />
            {options.data !== undefined && (
              <Select
                label="Avatar decoration"
                selectionMode="single"
                clearable
                placeholder="None"
                options={options.data.collectibles.decorations.map((item) => collectibleOption(item, "decoration"))}
                value={pickOr(edit.avatar_decoration_sku_id, look.avatar_decoration_sku_id)}
                onSelectionChange={(sku) => set({ avatar_decoration_sku_id: sku ?? null })}
              />
            )}
          </Section>

          <Section collapsible title="Server banner" key={`banner-${resetEpoch}`}>
            <ImageInput
              label="Server banner"
              current={look.banner_url}
              onChange={(banner) =>
                setEdit((prev) => {
                  const next = { ...prev };
                  delete next.banner;
                  return banner === undefined ? next : { ...next, banner };
                })
              }
            />
            <label className="inline-field">
              <span>Banner colour</span>
              <input
                type="color"
                value={edit.accent_color === undefined ? (look.accent_color ?? "#5865f2") : (edit.accent_color ?? "#5865f2")}
                onChange={(event) => set({ accent_color: event.target.value })}
              />
              <Button variant="secondary" size="xs" text="Clear" onClick={() => set({ accent_color: null })} />
            </label>
            <SurpriseColorButton onChange={(accent_color) => set({ accent_color })} />
          </Section>


          <Section collapsible title="Profile theme colours" description="Primary and accent colours for your profile card in this server.">
            <ThemeColorsEditor
              value={edit.theme_colors === undefined ? look.theme_colors : edit.theme_colors}
              onChange={(theme_colors) => set({ theme_colors })}
            />
          </Section>

          {options.data !== undefined && (
            <>
              <Section collapsible title="Nameplate" description="Only owned items are listed.">
                <Select
                  hideLabel
                  label="Nameplate"
                  selectionMode="single"
                  clearable
                  placeholder="None"
                  options={options.data.collectibles.nameplates.map((item) => collectibleOption(item, "nameplate"))}
                  value={pickOr(edit.nameplate_sku_id, look.nameplate?.sku_id ?? null)}
                  onSelectionChange={(sku) => set({ nameplate_sku_id: sku ?? null })}
                />
              </Section>
              <Section collapsible title="Profile effect" description="Only owned items are listed.">
                <Select
                  hideLabel
                  label="Profile effect"
                  selectionMode="single"
                  clearable
                  placeholder="None"
                  options={options.data.collectibles.profile_effects.map(profileEffectOption)}
                  value={pickOr(edit.profile_effect_id, look.profile_effect_id)}
                  onSelectionChange={(id) => set({ profile_effect_id: id ?? null })}
                />
              </Section>
              <Section collapsible title="Profile frame" description="Only owned items are listed.">
                <Select
                  hideLabel
                  label="Profile frame"
                  selectionMode="single"
                  clearable
                  placeholder="None"
                  options={options.data.collectibles.profile_frames.map((item) => collectibleOption(item, "frame"))}
                  value={pickOr(edit.profile_frame_sku_id, look.profile_frame_sku_id)}
                  onSelectionChange={(sku) => set({ profile_frame_sku_id: sku ?? null })}
                />
              </Section>
            </>
          )}

          <Section collapsible title="Saved layouts" description="Save and restore layouts specific to this server.">
            <form
              className="inline-form"
              onSubmit={(event) => {
                event.preventDefault();
                if (layoutName.trim() !== "") {
                  saveLayout.mutate();
                }
              }}
            >
              <TextInput
                label="Save current server profile as"
                placeholder="Layout name"
                maxLength={100}
                value={layoutName}
                onChange={setLayoutName}
              />
              <Button
                type="submit"
                icon={SaveIcon} text="Save layout"
                disabled={layoutName.trim() === ""}
                loading={saveLayout.isPending}
              />
            </form>
            {saveLayout.isError && <InlineNotice type="critical" message={errorMessage(saveLayout.error)} />}

            {detail.layouts.length === 0 ? (
              <Text variant="body-sm/normal" color="text-muted">
                No layouts saved for this server yet.
              </Text>
            ) : (
              <div className="card-grid">
                {detail.layouts.map((layout) => (
                  <ServerLayoutCard
                    key={layout.id}
                    guildId={guildId}
                    layout={layout}
                    globalLook={current.data?.look}
                    onApplied={async () => {
                      setStatusMessage("Applied layout to this server.");
                      await refreshServer();
                    }}
                    onDeleted={refreshServer}
                  />
                ))}
              </div>
            )}
          </Section>

          {profiles.data !== undefined && profiles.data.length > 0 && (
            <Section
              collapsible title="Apply a global snapshot"
              description="Copy supported fields (nickname, bio, pronouns, images, collectibles and name style) from a saved global snapshot into this server."
            >
              <Select
                label="Global snapshot"
                selectionMode="single"
                placeholder="Choose a snapshot"
                options={profiles.data.map((p) => ({ id: String(p.id), label: p.name, value: p.id }))}
                value={selectedProfileId}
                onSelectionChange={(value) => {
                  setSelectedProfileId(value ?? null);
                  setGlobalApplyResult(null);
                  setGlobalExcluded([]);
                }}
              />
              <div>
                <Button
                  variant="secondary"
                  text="Apply snapshot to server"
                  disabled={selectedProfileId === null}
                  loading={applyGlobal.isPending}
                  onClick={() => {
                    if (selectedProfileId !== null) {
                      setGlobalExcluded([]);
                      applyGlobal.mutate({ profileId: selectedProfileId, exclude: [] });
                    }
                  }}
                />
              </div>
              {applyGlobal.isError && <InlineNotice type="critical" message={errorMessage(applyGlobal.error)} />}
              {globalApplyResult !== null && globalApplyResult.failed_fields.length > 0 && selectedProfileId !== null && (
                <InlineNotice
                  type="warning"
                  title="Discord rejected part of this snapshot"
                  message={
                    <Stack gap={8}>
                      {globalApplyResult.failed_fields.map((item) => (
                        <Text key={item.field} variant="body-xs/normal">
                          <strong>{item.label}:</strong> {item.message}
                        </Text>
                      ))}
                      <div>
                        <Button
                          size="xs"
                          text={`Apply without ${globalApplyResult.failed_fields.map((f) => f.label).join(", ")}`}
                          loading={applyGlobal.isPending}
                          onClick={() => {
                            const next = [
                              ...new Set([...globalExcluded, ...globalApplyResult.failed_fields.map((f) => f.field)]),
                            ];
                            setGlobalExcluded(next);
                            applyGlobal.mutate({ profileId: selectedProfileId, exclude: next });
                          }}
                        />
                      </div>
                    </Stack>
                  }
                />
              )}
            </Section>
          )}
        </Stack>

        <aside className="sticky">
          <Stack gap={16}>
            <PreviewCard
              base={withGlobalFallback(look, detail.nick, current.data?.look)}
              preview={withGlobalFallback(
                mergePreviewLook(look, edit, options.data),
                edit.nick === undefined ? detail.nick : edit.nick,
                current.data?.look,
              )}
              pending={pending}
              title={(edit.nick === undefined ? detail.nick : edit.nick) ?? detail.guild.name}
            />
            <PendingChangesPanel changes={pendingChanges} onRevert={revertField} />
            <Section title="Save or apply">
              <TextInput
                label={pending ? "Save these edits as a layout (without applying)" : "Save current server profile as a layout"}
                placeholder="Layout name"
                maxLength={100}
                value={draftLayoutName}
                onChange={setDraftLayoutName}
              />
              <Stack direction="horizontal" gap={8} wrap>
                <Button
                  icon={CheckmarkSmallIcon} text="Apply to server"
                  disabled={!pending}
                  loading={saveEdit.isPending}
                  onClick={() => saveEdit.mutate()}
                />
                <Button
                  variant="secondary"
                  text={pending ? "Save layout (don't apply)" : "Save as layout"}
                  disabled={draftLayoutName.trim() === ""}
                  loading={saveDraftLayout.isPending}
                  onClick={() => saveDraftLayout.mutate()}
                />
                <Button variant="secondary" icon={TrashIcon} text="Discard" disabled={!pending} onClick={discardAll} />
                <Button
                  variant="secondary"
                  text="Reset to global default"
                  disabled={!hasOverrides}
                  onClick={resetToDefault}
                />
              </Stack>
              {saveEdit.isError && <InlineNotice type="critical" message={errorMessage(saveEdit.error)} />}
              {saveDraftLayout.isError && (
                <InlineNotice type="critical" message={errorMessage(saveDraftLayout.error)} />
              )}
            </Section>
            <ConceptsPanel
              concepts={concepts}
              pending={pending}
              storageError={storageError}
              onSaveConcept={(name) => saveConcept(name, edit, pendingChanges.length)}
              onLoadConcept={(concept) => {
                setEdit(concept.edit);
                setResetEpoch((n) => n + 1);
              }}
              onDeleteConcept={deleteConcept}
            />
          </Stack>
        </aside>
      </div>
    </Page>
  );
}

function ServerLayoutCard({
  guildId,
  layout,
  globalLook,
  onApplied,
  onDeleted,
}: {
  guildId: string;
  layout: LayoutView;
  globalLook: Look | undefined;
  onApplied: () => Promise<void>;
  onDeleted: () => Promise<void>;
}) {
  const [result, setResult] = useState<ApplyResult | null>(null);
  const [excluded, setExcluded] = useState<string[]>([]);

  const apply = useMutation({
    mutationFn: (exclude: string[]) => api.applyLayout(guildId, layout.id, exclude),
    onSuccess: async (data) => {
      setResult(data);
      if (data.applied) {
        setExcluded([]);
        await onApplied();
      }
    },
  });

  const remove = useMutation({
    mutationFn: () => api.deleteLayout(guildId, layout.id),
    onSuccess: onDeleted,
  });

  return (
    <div className={layout.is_applied ? "snapshot-card snapshot-card-applied" : "snapshot-card"}>
      <div className="snapshot-card-header">
        <Text variant="heading-md/semibold">{layout.name}</Text>
        {layout.is_applied && <span className="tag-pill">Applied</span>}
      </div>
      <ProfileCard look={withGlobalFallback(layout.look, layout.nick, globalLook)} title={layout.nick ?? layout.name} />
      <div className="snapshot-card-footer">
        <Text variant="body-xs/normal" color="text-muted">
          Saved {formatDate(layout.created_at)}
        </Text>
        <Stack direction="horizontal" gap={8} wrap>
          <Button
            size="sm"
            text={layout.is_applied ? "Re-apply" : "Apply"}
            variant={layout.is_applied ? "secondary" : "primary"}
            loading={apply.isPending}
            onClick={() => {
              setExcluded([]);
              apply.mutate([]);
            }}
          />
          <ConfirmButton
            text="Delete"
            confirmText={`Delete layout "${layout.name}"?`}
            loading={remove.isPending}
            onConfirm={() => remove.mutate()}
          />
        </Stack>
      </div>
      {apply.isError && <InlineNotice type="critical" message={errorMessage(apply.error)} />}
      {remove.isError && <InlineNotice type="critical" message={errorMessage(remove.error)} />}
      {result !== null && result.failed_fields.length > 0 && (
        <InlineNotice
          type="warning"
          title="Discord rejected part of this layout"
          message={
            <Stack gap={8}>
              {result.failed_fields.map((item) => (
                <Text key={item.field} variant="body-xs/normal">
                  <strong>{item.label}:</strong> {item.message}
                </Text>
              ))}
              <div>
                <Button
                  size="xs"
                  text={`Apply without ${result.failed_fields.map((f) => f.label).join(", ")}`}
                  loading={apply.isPending}
                  onClick={() => {
                    const next = [...new Set([...excluded, ...result.failed_fields.map((f) => f.field)])];
                    setExcluded(next);
                    apply.mutate(next);
                  }}
                />
              </div>
            </Stack>
          }
        />
      )}
    </div>
  );
}
