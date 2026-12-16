import { CheckmarkSmallIcon, SaveIcon, TrashIcon } from "@discord-mana/icons";
import { Button, InlineNotice, Select, Stack, Text, TextArea, TextInput } from "@discord-mana/components";
import { useMutation, useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { keys, useInvalidateProfiles, useSession } from "../api/hooks.ts";
import type { BadgeOption, CurrentView, EditResult, LiveEdit, ProfileOptions, TaggedGuild, TypingIndicatorInput } from "../api/schema.ts";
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
import { BadgeEditor, ImageInput, StyleEditor, SurpriseColorButton, ThemeColorsEditor, collectibleOption, profileEffectOption, TypingEditor, badgeSettings } from "../components/editors.tsx";
import { Changes, ErrorNotice, Loading, Page, Section } from "../components/ui.tsx";

export function CurrentPage() {
  const session = useSession();
  const current = useQuery({
    queryKey: keys.current,
    queryFn: api.current,
    enabled: session.data?.discord_connected === true,
  });

  if (session.data?.discord_connected !== true) {
    return (
      <Page title="Current profile">
        <InlineNotice
          type="info"
          message={
            <>
              Connect your Discord account on the <Link to="/account">Account</Link> page to see and edit your live
              profile.
            </>
          }
        />
      </Page>
    );
  }
  if (current.isPending) {
    return <Loading />;
  }
  if (current.isError) {
    return <ErrorNotice error={current.error} onRetry={() => void current.refetch()} />;
  }
  return <CurrentEditor view={current.data} key={JSON.stringify(current.data.look)} />;
}

function describeLiveChanges(edit: LiveEdit, view: CurrentView): PendingChange[] {
  const look = view.look;
  const list: PendingChange[] = [];
  if (edit.global_name !== undefined) {
    list.push({ key: "global_name", label: "Display name", from: shortValue(look.global_name), to: shortValue(edit.global_name) });
  }
  if (edit.pronouns !== undefined) {
    list.push({ key: "pronouns", label: "Pronouns", from: shortValue(look.pronouns), to: shortValue(edit.pronouns) });
  }
  if (edit.bio !== undefined) {
    list.push({ key: "bio", label: "About me", from: shortValue(look.bio), to: shortValue(edit.bio) });
  }
  if (edit.accent_color !== undefined) {
    list.push({ key: "accent_color", label: "Banner colour", from: shortValue(look.accent_color), to: shortValue(edit.accent_color) });
  }
  if (edit.note !== undefined) {
    list.push({ key: "note", label: "Note", from: shortValue(look.note), to: shortValue(edit.note) });
  }
  if (edit.avatar !== undefined) {
    list.push({ key: "avatar", label: "Avatar", from: look.avatar_url === null ? "None" : "Current", to: edit.avatar === null ? "Removed" : "New upload" });
  }
  if (edit.avatar_id !== undefined) {
    list.push({ key: "avatar_id", label: "Avatar", from: look.avatar_url === null ? "None" : "Current", to: "Recent avatar" });
  }
  if (edit.banner !== undefined) {
    list.push({ key: "banner", label: "Banner", from: look.banner_url === null ? "None" : "Current", to: edit.banner === null ? "Removed" : "New upload" });
  }
  if (edit.display_name !== undefined) {
    list.push({ key: "display_name", label: "Display name style", from: "Current style", to: "Updated style" });
  }
  if (edit.avatar_decoration_sku_id !== undefined) {
    list.push({
      key: "avatar_decoration_sku_id",
      label: "Avatar decoration",
      from: shortValue(look.avatar_decoration_sku_id),
      to: shortValue(edit.avatar_decoration_sku_id),
    });
  }
  if (edit.nameplate_sku_id !== undefined) {
    list.push({
      key: "nameplate_sku_id",
      label: "Nameplate",
      from: shortValue(look.nameplate?.label ?? look.nameplate?.sku_id),
      to: shortValue(edit.nameplate_sku_id),
    });
  }
  if (edit.profile_effect_id !== undefined) {
    list.push({
      key: "profile_effect_id",
      label: "Profile effect",
      from: shortValue(look.profile_effect_id),
      to: shortValue(edit.profile_effect_id),
    });
  }
  if (edit.profile_frame_sku_id !== undefined) {
    list.push({
      key: "profile_frame_sku_id",
      label: "Profile frame",
      from: shortValue(look.profile_frame_sku_id),
      to: shortValue(edit.profile_frame_sku_id),
    });
  }
  if (edit.theme_colors !== undefined) {
    list.push({
      key: "theme_colors",
      label: "Theme colours",
      from: formatThemeColors(look.theme_colors),
      to: formatThemeColors(edit.theme_colors),
    });
  }
  if (edit.tag_guild_id !== undefined) {
    list.push({
      key: "tag_guild_id",
      label: "Server tag",
      from: shortValue(view.tag?.tag ?? view.tag?.name),
      to: edit.tag_guild_id === null ? "No tag" : `Server ${edit.tag_guild_id}`,
    });
  }
  if (edit.typing_indicator !== undefined) {
    list.push({
      key: "typing_indicator",
      label: "Typing indicator",
      from: look.typing_indicator === null ? "Default" : "Custom",
      to: edit.typing_indicator === null ? "Default" : "Updated",
    });
  }
  if (edit.badges !== undefined) {
    const shown = edit.badges.display_order?.length ?? 0;
    const hidden = edit.badges.hidden_badges?.length ?? 0;
    list.push({
      key: "badges",
      label: "Badges",
      from: "Current order",
      to: `${shown} shown, ${hidden} hidden`,
    });
  }
  return list;
}

function CurrentEditor({ view }: { view: CurrentView }) {
  const invalidate = useInvalidateProfiles();
  const options = useQuery({ queryKey: keys.currentOptions, queryFn: api.currentOptions });
  const [refreshTags, setRefresh] = useState(false);
  const tags = useQuery({ queryKey: [...keys.currentTags, refreshTags], queryFn: () => api.currentTags(refreshTags) });
  const [edit, setEdit] = useState<LiveEdit>({});
  const [resetEpoch, setResetEpoch] = useState(0);
  const [saveAs, setSaveAs] = useState("");
  const [result, setResult] = useState<EditResult | null>(null);
  const [savedSnapshotId, setSavedSnapshotId] = useState<number | null>(null);
  const look = view.look;
  const caps = view.capabilities;
  const set = (patch: Partial<LiveEdit>) => setEdit((previous) => ({ ...previous, ...patch }));
  const pendingChanges = describeLiveChanges(edit, view);
  const pending = pendingChanges.length > 0;

  const { concepts, saveConcept, deleteConcept, storageError } = useLocalConcepts<LiveEdit>("profile-store:concepts:current");
  const blocker = useUnsavedGuard(pending);

  const discardAll = () => {
    setEdit({});
    setResetEpoch((n) => n + 1);
  };

  const revertField = (key: string) => {
    setEdit((prev) => {
      const next = { ...prev };
      delete next[key as keyof LiveEdit];
      return next;
    });
    if (key === "avatar" || key === "banner" || key === "badges" || key === "typing_indicator") {
      setResetEpoch((n) => n + 1);
    }
  };

  const save = useMutation({
    mutationFn: () => api.editCurrent(saveAs.trim() === "" ? edit : { ...edit, save_as: saveAs.trim() }),
    onSuccess: async (data) => {
      setResult(data);
      setSavedSnapshotId(null);
      setEdit({});
      setSaveAs("");
      setResetEpoch((n) => n + 1);
      await invalidate();
    },
  });
  const saveSnapshotOnly = useMutation({
    mutationFn: () => api.saveCurrent(saveAs.trim()),
    onSuccess: async (created) => {
      setResult(null);
      setSavedSnapshotId(created.id);
      setSaveAs("");
      await invalidate();
    },
  });
  const refresh = useMutation({ mutationFn: api.refreshCurrent, onSuccess: invalidate });
  const savePrevious = useMutation({
    mutationFn: (name: string) => api.saveCurrent(name),
    onSuccess: invalidate,
  });

  return (
    <Page
      title="Current profile"
      actions={
        <Button
          variant="secondary"
          text="Reload from Discord"
          loading={refresh.isPending}
          onClick={() => refresh.mutate()}
        />
      }
    >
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
          {view.has_pending_snapshot && (
            <SavePrevious onSave={(name) => savePrevious.mutate(name)} loading={savePrevious.isPending} />
          )}
          {refresh.isError && <ErrorNotice error={refresh.error} />}

          <Section collapsible title="Display name">
            <TextInput
              hideLabel
              label="Display name"
              maxLength={32}
              value={edit.global_name === undefined ? (look.global_name ?? "") : (edit.global_name ?? "")}
              onChange={(value) => set({ global_name: value === "" ? null : value })}
            />
            <h3 className="field-group-title">Display name style</h3>
            {!caps.can_style_display_name && <Text variant="body-xs/normal" color="text-muted">Display name styles need Nitro.</Text>}
            <StyleEditor
              disabled={!caps.can_style_display_name}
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
          <Section collapsible title="Pronouns">
            <TextInput
              hideLabel
              label="Pronouns"
              maxLength={40}
              value={edit.pronouns === undefined ? (look.pronouns ?? "") : (edit.pronouns ?? "")}
              onChange={(value) => set({ pronouns: value === "" ? null : value })}
            />
          </Section>
          <Section collapsible title="About me">
            <TextArea
              hideLabel
              rows={4}
              label="About me"
              maxLength={190}
              showRemainingCharacterCount
              value={edit.bio === undefined ? (look.bio ?? "") : (edit.bio ?? "")}
              onChange={(value) => set({ bio: value === "" ? null : value })}
            />
          </Section>
          <Section collapsible title="Note (only you see it)">
            <TextArea
              hideLabel
              rows={4}
              label="Note (only you see it)"
              maxLength={256}
              value={edit.note === undefined ? (look.note ?? "") : (edit.note ?? "")}
              onChange={(value) => set({ note: value === "" ? null : value })}
            />
          </Section>

          <Section collapsible title="Avatar" key={`avatar-${resetEpoch}`}>
            <ImageInput
              label="Avatar"
              current={look.avatar_url}
              onChange={(avatar) =>
                setEdit((prev) => {
                  const next = { ...prev };
                  delete next.avatar;
                  delete next.avatar_id;
                  return avatar === undefined ? next : { ...next, avatar };
                })
              }
            />
            {options.data !== undefined && options.data.recent_avatars.length > 0 && (
              <RecentAvatars options={options.data} selected={edit.avatar_id} onPick={(avatar_id) => set({ avatar_id })} />
            )}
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

          <Section collapsible title="Banner" key={`banner-${resetEpoch}`}>
            <ImageInput
              label="Banner"
              current={look.banner_url}
              disabled={!caps.can_set_banner}
              onChange={(banner) =>
                setEdit((prev) => {
                  const next = { ...prev };
                  delete next.banner;
                  return banner === undefined ? next : { ...next, banner };
                })
              }
            />
            {!caps.can_set_banner && <Text variant="body-xs/normal" color="text-muted">Banners need Nitro.</Text>}
            <label className="inline-field">
              <span>Banner colour</span>
              <input
                type="color"
                value={edit.accent_color ?? look.accent_color ?? "#5865f2"}
                onChange={(event) => set({ accent_color: event.target.value })}
              />
            </label>
            <SurpriseColorButton onChange={(accent_color) => set({ accent_color })} />
          </Section>


          <Section
            collapsible title="Profile theme colours"
            description={caps.can_edit_theme_colors ? "Primary and accent colours for your profile card." : "Needs Nitro."}
          >
            <ThemeColorsEditor
              disabled={!caps.can_edit_theme_colors}
              value={edit.theme_colors === undefined ? look.theme_colors : edit.theme_colors}
              onChange={(theme_colors) => set({ theme_colors })}
            />
          </Section>

          <Collectibles view={view} options={options.data} edit={edit} set={set} />
          <ServerTag view={view} edit={edit} set={set} tags={tags} setRefresh={setRefresh} />

          <Section collapsible title="Typing indicator">
            <TypingEditor
              key={`typing-${resetEpoch}`}
              value={
                edit.typing_indicator === undefined
                  ? (look.typing_indicator as TypingIndicatorInput | null)
                  : edit.typing_indicator
              }
              onChange={(typing_indicator) => set({ typing_indicator })}
            />
          </Section>

          <Badges
            key={`badges-${resetEpoch}`}
            canEdit={caps.can_edit_badges}
            onChange={(badges) => set({ badges: badgeSettings(badges) })}
          />
        </Stack>

        <aside className="sticky">
          <Stack gap={16}>
            <PreviewCard base={look} preview={mergePreviewLook(look, edit, options.data, tags.data)} pending={pending} />
            <PendingChangesPanel changes={pendingChanges} onRevert={revertField} />
            <Section title="Save">
              <TextInput
                label={pending ? "Also save as a snapshot (optional)" : "Save current profile as a snapshot"}
                placeholder="Snapshot name"
                maxLength={100}
                value={saveAs}
                onChange={setSaveAs}
              />
              <Stack direction="horizontal" gap={8} wrap>
                {pending ? (
                  <>
                    <Button
                      icon={CheckmarkSmallIcon} text="Apply to Discord"
                      loading={save.isPending}
                      onClick={() => save.mutate()}
                    />
                    <Button variant="secondary" icon={TrashIcon} text="Discard" onClick={discardAll} />
                  </>
                ) : (
                  <Button
                    icon={SaveIcon} text="Save as snapshot"
                    disabled={saveAs.trim() === ""}
                    loading={saveSnapshotOnly.isPending}
                    onClick={() => saveSnapshotOnly.mutate()}
                  />
                )}
              </Stack>
              {save.isError && <InlineNotice type="critical" message={errorMessage(save.error)} />}
              {saveSnapshotOnly.isError && (
                <InlineNotice type="critical" message={errorMessage(saveSnapshotOnly.error)} />
              )}
              {savedSnapshotId !== null && (
                <InlineNotice
                  type="success"
                  message={
                    <>
                      Snapshot saved. <Link to={`/profiles/${savedSnapshotId}`}>Open the saved snapshot</Link>
                    </>
                  }
                />
              )}
              {result !== null && (
                <Stack gap={8}>
                  <Changes changes={result.changes} />
                  {result.snapshot_id !== null && (
                    <Link to={`/profiles/${result.snapshot_id}`}>Open the saved snapshot</Link>
                  )}
                </Stack>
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

function SavePrevious({ onSave, loading }: { onSave: (name: string) => void; loading: boolean }) {
  const [name, setName] = useState("Before my last edit");
  return (
    <InlineNotice
      type="warning"
      title="Your previous profile isn't saved"
      message={
        <Stack gap={8}>
          <Text variant="body-sm/normal">You changed your live profile. Save how it looked before?</Text>
          <TextInput label="Name" hideLabel value={name} maxLength={100} onChange={setName} />
        </Stack>
      }
      action={{ text: "Save it", onClick: () => onSave(name), loading }}
    />
  );
}

function RecentAvatars({
  options,
  selected,
  onPick,
}: {
  options: ProfileOptions;
  selected: string | undefined;
  onPick: (id: string) => void;
}) {
  return (
    <div>
      <Text variant="body-sm/medium">Recent avatars</Text>
      <div className="recent-avatars">
        {options.recent_avatars.map((avatar) => (
          <button
            type="button"
            key={avatar.id}
            className={avatar.id === selected ? "recent-avatar selected" : "recent-avatar"}
            aria-pressed={avatar.id === selected}
            aria-label={avatar.description ?? "Recent avatar"}
            onClick={() => onPick(avatar.id)}
          >
            <img src={avatar.url} alt="" width={48} height={48} />
          </button>
        ))}
      </div>
    </div>
  );
}

type Setter = (patch: Partial<LiveEdit>) => void;

const pickOr = (value: string | null | undefined, fallback: string | null) => (value === undefined ? fallback : value);

function Collectibles({
  view,
  options,
  edit,
  set,
}: {
  view: CurrentView;
  options: ProfileOptions | undefined;
  edit: LiveEdit;
  set: Setter;
}) {
  if (options === undefined) {
    return <Loading label="Loading your collectibles…" />;
  }
  const { nameplates, profile_effects, profile_frames } = options.collectibles;
  return (
    <>
      <Section collapsible title="Nameplate" description="Only owned items are listed.">
        <Select
          hideLabel
          label="Nameplate"
          selectionMode="single"
          clearable
          placeholder="None"
          options={nameplates.map((item) => collectibleOption(item, "nameplate"))}
          value={pickOr(edit.nameplate_sku_id, view.look.nameplate?.sku_id ?? null)}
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
          options={profile_effects.map(profileEffectOption)}
          value={pickOr(edit.profile_effect_id, view.look.profile_effect_id)}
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
          options={profile_frames.map((item) => collectibleOption(item, "frame"))}
          value={pickOr(edit.profile_frame_sku_id, view.look.profile_frame_sku_id)}
          onSelectionChange={(sku) => set({ profile_frame_sku_id: sku ?? null })}
        />
      </Section>
    </>
  );
}

function ServerTag({ view, edit, set, tags, setRefresh }: {
  view: CurrentView;
  edit: LiveEdit;
  set: Setter;
  tags: UseQueryResult<TaggedGuild[]>;
  setRefresh: (value: boolean) => void;
}) {
  return (
    <Section collapsible title="Server tag">
      {tags.isPending ? (
        <Loading label="Checking which servers offer a tag…" />
      ) : tags.isError ? (
        <ErrorNotice error={tags.error} />
      ) : (
        <Select
          label="Tag"
          selectionMode="single"
          clearable
          placeholder="No tag"
          options={tags.data.map((guild) => ({ id: guild.id, label: `${guild.tag} · ${guild.name}`, value: guild.id }))}
          value={edit.tag_guild_id === undefined ? (view.tag?.id ?? null) : edit.tag_guild_id}
          onSelectionChange={(id) => set({ tag_guild_id: id ?? null })}
        />
      )}
      <div>
        <Button variant="secondary" size="sm" text="Refresh tag list" onClick={() => setRefresh(true)} />
      </div>
    </Section>
  );
}

function Badges({ canEdit, onChange }: { canEdit: boolean; onChange: (badges: BadgeOption[]) => void }) {
  const badges = useQuery({ queryKey: keys.currentBadges, queryFn: api.currentBadges });
  const [order, setOrder] = useState<BadgeOption[] | null>(null);
  return (
    <Section
      collapsible title="Badges"
      description={canEdit ? "Choose the order of your badges, and hide the ones you don't want shown." : "Hiding and ordering badges needs Nitro."}
    >
      {badges.isPending ? (
        <Loading />
      ) : badges.isError ? (
        <ErrorNotice error={badges.error} />
      ) : (
        <BadgeEditor
          badges={order ?? badges.data.badges}
          disabled={!canEdit}
          onChange={(next) => {
            setOrder(next);
            onChange(next);
          }}
        />
      )}
    </Section>
  );
}
