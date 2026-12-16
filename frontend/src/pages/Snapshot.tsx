import { CheckmarkSmallIcon, DownloadIcon, SaveIcon, TrashIcon } from "@discord-mana/icons";
import { Button, Checkbox, InlineNotice, Select, Stack, Text, TextArea, TextInput } from "@discord-mana/components";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { keys, useCatalog, useInvalidateProfiles, useSession } from "../api/hooks.ts";
import type {
  ApplyResult,
  BadgeOption,
  ProfileOptions,
  ShareGroup,
  SnapshotEdit,
  SnapshotView,
  TypingIndicatorInput,
} from "../api/schema.ts";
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
import {
  BadgeEditor,
  ImageInput,
  StyleEditor,
  SurpriseColorButton,
  collectibleOption,
  profileEffectOption,
  ThemeColorsEditor,
  TypingEditor,
  badgeSettings,
  badgesFromSettings,
} from "../components/editors.tsx";
import { ConfirmButton, ErrorNotice, LinkButton, Loading, Page, Section, formatDate } from "../components/ui.tsx";

export function SnapshotPage() {
  const { profileId } = useParams();
  const id = Number(profileId);
  const validId = Number.isInteger(id) && id > 0;
  const profile = useQuery({
    queryKey: keys.profile(id),
    queryFn: () => api.profile(id),
    enabled: validId,
  });

  if (!validId) {
    return (
      <Page title="Snapshot not found">
        <InlineNotice type="critical" message="Invalid snapshot ID." />
        <LinkButton to="/profiles" text="Back to saved profiles" />
      </Page>
    );
  }
  if (profile.isPending) {
    return <Loading />;
  }
  if (profile.isError) {
    return <ErrorNotice error={profile.error} onRetry={() => void profile.refetch()} />;
  }
  return <SnapshotDetail snapshot={profile.data} key={profile.data.updated_at} />;
}

function describeSnapshotChanges(edit: SnapshotEdit, snapshot: SnapshotView): PendingChange[] {
  const look = snapshot.look;
  const list: PendingChange[] = [];
  if (edit.name !== undefined) {
    list.push({ key: "name", label: "Snapshot name", from: shortValue(snapshot.name), to: shortValue(edit.name) });
  }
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
  if (edit.banner !== undefined) {
    list.push({ key: "banner", label: "Banner", from: look.banner_url === null ? "None" : "Current", to: edit.banner === null ? "Removed" : "New upload" });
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
  if (edit.typing_indicator !== undefined) {
    list.push({ key: "typing_indicator", label: "Typing indicator", from: look.typing_indicator === null ? "Default" : "Custom", to: edit.typing_indicator === null ? "Default" : "Updated" });
  }
  if (edit.badges !== undefined) {
    list.push({
      key: "badges",
      label: "Badges",
      from: look.badge_settings === null ? "Not stored" : "Stored",
      to: edit.badges === null ? "Cleared" : "Updated",
    });
  }
  return list;
}

function SnapshotDetail({ snapshot }: { snapshot: SnapshotView }) {
  const session = useSession();
  const catalog = useCatalog();
  const navigate = useNavigate();
  const invalidate = useInvalidateProfiles();
  const connected = session.data?.discord_connected === true;
  const options = useQuery({
    queryKey: keys.currentOptions,
    queryFn: api.currentOptions,
    enabled: connected,
  });
  const liveBadges = useQuery({
    queryKey: keys.currentBadges,
    queryFn: api.currentBadges,
    enabled: connected,
  });

  const [edit, setEdit] = useState<SnapshotEdit>({});
  const [resetEpoch, setResetEpoch] = useState(0);
  const [editedBadges, setEditedBadges] = useState<BadgeOption[] | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const badgeList =
    editedBadges ??
    badgesFromSettings(
      snapshot.look.badge_settings,
      catalog.data?.badges ?? [],
      liveBadges.data?.badges ?? [],
    );

  const look = snapshot.look;
  const set = (patch: Partial<SnapshotEdit>) => {
    setSavedNotice(false);
    setEdit((previous) => ({ ...previous, ...patch }));
  };
  const pendingChanges = describeSnapshotChanges(edit, snapshot);
  const pending = pendingChanges.length > 0;

  const { concepts, saveConcept, deleteConcept, storageError } = useLocalConcepts<SnapshotEdit>(
    `profile-store:concepts:snapshot:${snapshot.id}`,
  );
  const blocker = useUnsavedGuard(pending);

  const discardAll = () => {
    setEdit({});
    setEditedBadges(null);
    setResetEpoch((n) => n + 1);
  };

  const revertField = (key: string) => {
    setEdit((prev) => {
      const next = { ...prev };
      delete next[key as keyof SnapshotEdit];
      return next;
    });
    if (key === "badges") {
      setEditedBadges(null);
    }
    if (key === "avatar" || key === "banner" || key === "typing_indicator") {
      setResetEpoch((n) => n + 1);
    }
  };

  const save = useMutation({
    mutationFn: () => api.editProfile(snapshot.id, edit),
    onSuccess: async () => {
      setEdit({});
      setSavedNotice(true);
      setResetEpoch((n) => n + 1);
      await invalidate();
    },
  });

  const remove = useMutation({
    mutationFn: () => api.deleteProfile(snapshot.id),
    onSuccess: async () => {
      setEdit({});
      await invalidate();
      await navigate("/profiles", { replace: true });
    },
  });

  return (
    <Page
      title={snapshot.name}
      actions={
        <>
          {snapshot.is_applied && <span className="tag-pill">Applied</span>}
          <LinkButton to="/profiles" text="All snapshots" />
        </>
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
          <Section collapsible title="Snapshot name">
            <TextInput
              hideLabel
              label="Snapshot name"
              maxLength={100}
              value={edit.name ?? snapshot.name}
              onChange={(value) => set({ name: value })}
            />
          </Section>
          <Section collapsible title="Display name">
            <TextInput
              hideLabel
              label="Display name"
              maxLength={32}
              value={edit.global_name === undefined ? (look.global_name ?? "") : (edit.global_name ?? "")}
              onChange={(value) => set({ global_name: value === "" ? null : value })}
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
          <Section collapsible title="Note">
            <TextArea
              hideLabel
              rows={4}
              label="Note"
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
                  return avatar === undefined ? next : { ...next, avatar };
                })
              }
            />
            {connected && options.data !== undefined && (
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
              <Button
                variant="secondary"
                size="xs"
                text="Clear"
                onClick={() => set({ accent_color: null })}
              />
            </label>
            <SurpriseColorButton onChange={(accent_color) => set({ accent_color })} />
          </Section>


          <Section collapsible title="Profile theme colours" description="Primary and accent colours for your profile card.">
            <ThemeColorsEditor
              value={edit.theme_colors === undefined ? look.theme_colors : edit.theme_colors}
              onChange={(theme_colors) => set({ theme_colors })}
            />
          </Section>

          {connected && (
            <SnapshotCollectibles snapshot={snapshot} options={options.data} edit={edit} set={set} />
          )}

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

          <Section
            collapsible title="Badges"
            description="Drag or move badges to set their order when this snapshot is applied. Clear badge settings so applying won't touch your badges."
          >
            {edit.badges === null ? (
              <InlineNotice
                type="info"
                message="Badge settings cleared. Applying this snapshot won't change your badges."
              />
            ) : badgeList.length > 0 ? (
              <BadgeEditor
                badges={badgeList}
                onChange={(next) => {
                  setEditedBadges(next);
                  set({ badges: badgeSettings(next) });
                }}
              />
            ) : (
              <Text variant="body-sm/normal" color="text-muted">
                This snapshot does not store custom badge settings.
              </Text>
            )}
            {(look.badge_settings !== null || edit.badges !== undefined) && edit.badges !== null && (
              <div>
                <Button
                  variant="secondary"
                  size="sm"
                  text="Don't touch badges on apply"
                  onClick={() => set({ badges: null })}
                />
              </div>
            )}
          </Section>

          <SharePanel profileId={snapshot.id} />

          <Section collapsible title="Danger zone">
            <ConfirmButton
              text="Delete snapshot"
              confirmText={`Permanently delete "${snapshot.name}"? This cannot be undone.`}
              loading={remove.isPending}
              onConfirm={() => remove.mutate()}
            />
            {remove.isError && <InlineNotice type="critical" message={errorMessage(remove.error)} />}
          </Section>
        </Stack>

        <aside className="sticky">
          <Stack gap={16}>
            <PreviewCard
              base={look}
              preview={mergePreviewLook(look, edit, options.data)}
              pending={pending}
              title={edit.name ?? snapshot.name}
            />
            <PendingChangesPanel changes={pendingChanges} onRevert={revertField} />

            <Section title="Save edits">
              <Text variant="body-xs/normal" color="text-muted">
                Created {formatDate(snapshot.created_at)} · Updated {formatDate(snapshot.updated_at)}
              </Text>
              <Stack direction="horizontal" gap={8} wrap>
                <Button
                  icon={SaveIcon} text="Save snapshot"
                  disabled={!pending}
                  loading={save.isPending}
                  onClick={() => save.mutate()}
                />
                <Button variant="secondary" icon={TrashIcon} text="Discard" disabled={!pending} onClick={discardAll} />
              </Stack>
              {save.isError && <InlineNotice type="critical" message={errorMessage(save.error)} />}
              {savedNotice && <InlineNotice type="success" message="Snapshot saved." />}
            </Section>

            <ConceptsPanel
              concepts={concepts}
              pending={pending}
              storageError={storageError}
              onSaveConcept={(name) => saveConcept(name, edit, pendingChanges.length)}
              onLoadConcept={(concept) => {
                setEdit(concept.edit);
                if (concept.edit.badges !== undefined && concept.edit.badges !== null) {
                  setEditedBadges(
                    badgesFromSettings(
                      concept.edit.badges as Record<string, unknown>,
                      catalog.data?.badges ?? [],
                      liveBadges.data?.badges ?? [],
                    ),
                  );
                } else {
                  setEditedBadges(null);
                }
                setResetEpoch((n) => n + 1);
              }}
              onDeleteConcept={deleteConcept}
            />

            <ApplyPanel profileId={snapshot.id} connected={connected} />
          </Stack>
        </aside>
      </div>
    </Page>
  );
}

function ApplyPanel({ profileId, connected }: { profileId: number; connected: boolean }) {
  const invalidate = useInvalidateProfiles();
  const [result, setResult] = useState<ApplyResult | null>(null);
  const [excluded, setExcluded] = useState<string[]>([]);
  const [saveCurrentAs, setSaveCurrentAs] = useState("Before apply");

  const apply = useMutation({
    mutationFn: (input: { force?: boolean; save_current_as?: string | null; exclude?: string[] }) =>
      api.applyProfile(profileId, input),
    onSuccess: async (data) => {
      setResult(data);
      if (data.applied) {
        setExcluded([]);
        await invalidate();
      }
    },
  });

  const retryExcluding = (fields: string[]) => {
    const next = [...new Set([...excluded, ...fields])];
    setExcluded(next);
    apply.mutate({ force: true, exclude: next });
  };

  if (!connected) {
    return (
      <Section title="Apply to Discord">
        <InlineNotice type="info" message="Connect your Discord token on the Account page to apply snapshots." />
      </Section>
    );
  }

  return (
    <Section title="Apply to Discord" description="Update your live Discord profile to match this snapshot.">
      <Button
        icon={CheckmarkSmallIcon} text="Apply to Discord"
        loading={apply.isPending}
        onClick={() => {
          setExcluded([]);
          apply.mutate({ force: false });
        }}
      />

      {apply.isError && <InlineNotice type="critical" message={errorMessage(apply.error)} />}

      {result !== null && result.failed_fields.length > 0 && (
        <InlineNotice
          type="warning"
          title="Discord rejected part of this profile"
          message={
            <Stack gap={8}>
              {result.failed_fields.map((item) => (
                <Text key={item.field} variant="body-sm/normal">
                  <strong>{item.label}:</strong> {item.message}
                </Text>
              ))}
              <div>
                <Button
                  size="sm"
                  text={`Apply without ${result.failed_fields.map((f) => f.label).join(", ")}`}
                  loading={apply.isPending}
                  onClick={() => retryExcluding(result.failed_fields.map((f) => f.field))}
                />
              </div>
            </Stack>
          }
        />
      )}

      {result?.needs_confirmation === true && (
        <InlineNotice
          type="warning"
          title="Your current live profile isn't saved"
          message={
            <Stack gap={8}>
              <Text variant="body-sm/normal">
                Save your current Discord profile first, or overwrite it without saving.
              </Text>
              <TextInput
                label="Save current profile as"
                maxLength={100}
                value={saveCurrentAs}
                onChange={setSaveCurrentAs}
              />
              <Stack direction="horizontal" gap={8} wrap>
                <Button
                  size="sm"
                  text="Save current & apply"
                  disabled={saveCurrentAs.trim() === ""}
                  loading={apply.isPending}
                  onClick={() => apply.mutate({ save_current_as: saveCurrentAs.trim(), exclude: excluded })}
                />
                <Button
                  variant="critical-secondary"
                  size="sm"
                  text="Apply without saving"
                  loading={apply.isPending}
                  onClick={() => apply.mutate({ force: true, exclude: excluded })}
                />
              </Stack>
            </Stack>
          }
        />
      )}

      {result?.applied === true && (
        <Stack gap={8}>
          <InlineNotice type="success" message="Applied to your live Discord profile." />
          {result.ignored.length > 0 && (
            <InlineNotice
              type="warning"
              title="Discord ignored some fields"
              message={`Discord didn't apply: ${result.ignored.join(", ")}.`}
            />
          )}
        </Stack>
      )}
    </Section>
  );
}

function SharePanel({ profileId }: { profileId: number }) {
  const groupsQuery = useQuery({ queryKey: keys.shareGroups, queryFn: api.shareGroups });
  const [selected, setSelected] = useState<string[] | null>(null);

  const share = useMutation({
    mutationFn: (groups: string[]) => api.share(profileId, groups),
    onSuccess: (payload) => {
      const content = typeof payload === "string" ? payload : JSON.stringify(payload, null, 2);
      const blob = new Blob([content], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `profile-${profileId}.profilestore.json`;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    },
  });

  if (groupsQuery.isPending) {
    return <Loading label="Loading share options…" />;
  }
  if (groupsQuery.isError) {
    return <ErrorNotice error={groupsQuery.error} />;
  }

  const groups: ShareGroup[] = groupsQuery.data;
  const active = selected ?? groups.filter((g) => g.default).map((g) => g.key);
  const toggle = (key: string, checked: boolean) => {
    setSelected(checked ? [...new Set([...active, key])] : active.filter((k) => k !== key));
  };

  return (
    <Section collapsible title="Share snapshot" description="Choose which parts to include in a downloadable share bundle.">
      <Stack gap={8}>
        {groups.map((group) => (
          <Checkbox
            key={group.key}
            label={group.label}
            checked={active.includes(group.key)}
            onChange={(checked) => toggle(group.key, checked)}
          />
        ))}
      </Stack>
      <div>
        <Button
          variant="secondary"
          icon={DownloadIcon} text="Download share file"
          disabled={active.length === 0}
          loading={share.isPending}
          onClick={() => share.mutate(active)}
        />
      </div>
      {share.isError && <InlineNotice type="critical" message={errorMessage(share.error)} />}
    </Section>
  );
}

const pickOr = (value: string | null | undefined, fallback: string | null) => (value === undefined ? fallback : value);

function SnapshotCollectibles({
  snapshot,
  options,
  edit,
  set,
}: {
  snapshot: SnapshotView;
  options: ProfileOptions | undefined;
  edit: SnapshotEdit;
  set: (patch: Partial<SnapshotEdit>) => void;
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
          value={pickOr(edit.nameplate_sku_id, snapshot.look.nameplate?.sku_id ?? null)}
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
          value={pickOr(edit.profile_effect_id, snapshot.look.profile_effect_id)}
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
          value={pickOr(edit.profile_frame_sku_id, snapshot.look.profile_frame_sku_id)}
          onSelectionChange={(sku) => set({ profile_frame_sku_id: sku ?? null })}
        />
      </Section>
    </>
  );
}
