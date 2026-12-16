import { SaveIcon } from "@discord-mana/icons";
import { Button, Heading, InlineNotice, Stack, Text, TextInput } from "@discord-mana/components";
import { useCallback, useEffect, useRef, useState } from "react";
import { type Blocker, useBeforeUnload, useBlocker } from "react-router";

import type {
  LiveEdit,
  Look,
  MemberEdit,
  ProfileOptions,
  SnapshotEdit,
  TaggedGuild,
} from "../api/schema.ts";
import { ProfileCard } from "./ProfileCard.tsx";
import { Section, formatDate } from "./ui.tsx";

export interface PendingChange {
  key: string;
  label: string;
  from: string;
  to: string;
}

export interface LocalConcept<T> {
  id: string;
  name: string;
  savedAt: string;
  changeCount: number;
  edit: T;
}

function readConcepts<T>(storageKey: string): LocalConcept<T>[] {
  try {
    const raw = window.localStorage.getItem(storageKey);
    if (raw === null) {
      return [];
    }
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as LocalConcept<T>[]) : [];
  } catch {
    return [];
  }
}

/** Store named local draft "concepts" in browser localStorage. */
export function useLocalConcepts<T>(storageKey: string) {
  const [concepts, setConcepts] = useState<LocalConcept<T>[]>(() => readConcepts<T>(storageKey));
  const [storageError, setStorageError] = useState<string | null>(null);

  const persist = useCallback(
    (next: LocalConcept<T>[]): boolean => {
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(next));
        setConcepts(next);
        setStorageError(null);
        return true;
      } catch {
        setStorageError("Couldn't save concept in browser storage (it may be too large if it includes big images).");
        return false;
      }
    },
    [storageKey],
  );

  const saveConcept = useCallback(
    (name: string, edit: T, changeCount: number): boolean => {
      const trimmed = name.trim() || `Concept (${new Date().toLocaleTimeString(undefined, { timeStyle: "short" })})`;
      const item: LocalConcept<T> = {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        name: trimmed,
        savedAt: new Date().toISOString(),
        changeCount,
        edit,
      };
      return persist([item, ...concepts]);
    },
    [concepts, persist],
  );

  const deleteConcept = useCallback(
    (id: string) => {
      persist(concepts.filter((item) => item.id !== id));
    },
    [concepts, persist],
  );

  return { concepts, saveConcept, deleteConcept, storageError };
}

/** Block in-app navigation and warn on tab close/reload when there are unsaved edits. */
export function useUnsavedGuard(pending: boolean): Blocker {
  const blocker = useBlocker(
    useCallback(
      ({ currentLocation, nextLocation }: { currentLocation: { pathname: string }; nextLocation: { pathname: string } }) =>
        pending && currentLocation.pathname !== nextLocation.pathname,
      [pending],
    ),
  );

  useBeforeUnload(
    useCallback(
      (event) => {
        if (!pending) {
          return;
        }
        event.preventDefault();
        event.returnValue = "";
      },
      [pending],
    ),
  );

  return blocker;
}

/** Sidebar panel listing every pending change with a one-click revert per field. */
export function PendingChangesPanel({
  changes,
  onRevert,
}: {
  changes: PendingChange[];
  onRevert: (key: string) => void;
}) {
  return (
    <Section title={`Pending changes (${changes.length})`}>
      {changes.length === 0 ? (
        <Text variant="body-sm/normal" color="text-muted">
          No unsaved changes.
        </Text>
      ) : (
        <ul className="pending-list">
          {changes.map((change) => (
            <li key={change.key} className="pending-item">
              <div className="pending-item-body">
                <Text variant="body-sm/semibold">{change.label}</Text>
                <Text variant="body-xs/normal" color="text-muted">
                  {change.from} → {change.to}
                </Text>
              </div>
              <Button
                variant="secondary"
                size="xs"
                text="✕"
                aria-label={`Revert ${change.label}`}
                onClick={() => onRevert(change.key)}
              />
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

/** Sidebar panel to save/load/delete local browser concepts. */
export function ConceptsPanel<T>({
  concepts,
  pending,
  storageError,
  onSaveConcept,
  onLoadConcept,
  onDeleteConcept,
}: {
  concepts: LocalConcept<T>[];
  pending: boolean;
  storageError: string | null;
  onSaveConcept: (name: string) => boolean;
  onLoadConcept: (concept: LocalConcept<T>) => void;
  onDeleteConcept: (id: string) => void;
}) {
  const [name, setName] = useState("");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  return (
    <Section
      title="Local concepts"
      description="Saved only in this browser. Nothing is sent to Discord or the server."
    >
      <form
        className="inline-form"
        onSubmit={(event) => {
          event.preventDefault();
          if (!pending) {
            return;
          }
          if (onSaveConcept(name)) {
            setSavedMsg("Saved as a local concept.");
            setName("");
          }
        }}
      >
        <TextInput
          label="Concept name"
          placeholder="e.g. Summer look draft"
          maxLength={80}
          value={name}
          onChange={(next) => {
            setSavedMsg(null);
            setName(next);
          }}
        />
        <Button type="submit" variant="secondary" size="sm" icon={SaveIcon} text="Save concept" disabled={!pending} />
      </form>

      {savedMsg !== null && <InlineNotice type="success" message={savedMsg} />}
      {storageError !== null && <InlineNotice type="critical" message={storageError} />}

      {concepts.length > 0 && (
        <ul className="concept-list">
          {concepts.map((concept) => (
            <li key={concept.id} className="concept-item">
              <div className="concept-item-meta">
                <Text variant="body-sm/semibold" lineClamp={1}>
                  {concept.name}
                </Text>
                <Text variant="body-xs/normal" color="text-muted">
                  {concept.changeCount === 1 ? "1 change" : `${concept.changeCount} changes`} ·{" "}
                  {formatDate(concept.savedAt)}
                </Text>
              </div>
              <Stack direction="horizontal" gap={4} wrap>
                <Button variant="secondary" size="xs" text="Load" onClick={() => onLoadConcept(concept)} />
                <Button
                  variant="critical-secondary"
                  size="xs"
                  text="✕"
                  aria-label={`Delete concept ${concept.name}`}
                  onClick={() => onDeleteConcept(concept.id)}
                />
              </Stack>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

/** Modal shown when the user tries to navigate away with unsaved changes. */
export function LeaveGuardModal({
  blocker,
  changeCount,
  storageError,
  onSaveConceptAndLeave,
  onDiscardAndLeave,
}: {
  blocker: Blocker;
  changeCount: number;
  storageError: string | null;
  onSaveConceptAndLeave: (name: string) => boolean;
  onDiscardAndLeave: () => void;
}) {
  const [conceptName, setConceptName] = useState("");
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (blocker.state !== "blocked" || dialog === null) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog.showModal();
    return () => {
      dialog.close();
      previousFocus?.focus();
    };
  }, [blocker.state]);

  if (blocker.state !== "blocked") {
    return null;
  }

  return (
      <dialog ref={dialogRef} className="modal-card" aria-labelledby="unsaved-dialog-title" onCancel={(event) => { event.preventDefault(); blocker.reset(); }}>
        <Stack gap={16}>
          <Heading id="unsaved-dialog-title" variant="heading-lg/semibold">
            Unsaved changes
          </Heading>
          <Text variant="body-sm/normal" color="text-muted">
            You have {changeCount === 1 ? "1 unsaved change" : `${changeCount} unsaved changes`}. Save them as a local
            concept in your browser, discard them, or stay on this page to apply them.
          </Text>
          <TextInput
            label="Concept name (optional)"
            placeholder="Draft concept"
            maxLength={80}
            value={conceptName}
            onChange={setConceptName}
          />
          {storageError !== null && <InlineNotice type="critical" message={storageError} />}
          <Stack direction="horizontal" gap={8} wrap>
            <Button
              text="Save as concept & leave"
              onClick={() => {
                if (onSaveConceptAndLeave(conceptName)) {
                  setConceptName("");
                  blocker.proceed();
                }
              }}
            />
            <Button
              variant="critical-secondary"
              text="Discard & leave"
              onClick={() => {
                onDiscardAndLeave();
                blocker.proceed();
              }}
            />
            <Button variant="secondary" text="Stay on page" onClick={() => blocker.reset()} />
          </Stack>
        </Stack>
      </dialog>
  );
}

/** Shorten a value for the pending-changes sidebar. */
export function shortValue(value: string | null | undefined, empty = "None"): string {
  if (value === null || value === undefined || value === "") {
    return empty;
  }
  return value.length > 48 ? `${value.slice(0, 45)}…` : value;
}

/** Format a two-colour profile theme for the pending-changes sidebar. */
export function formatThemeColors(colors: number[] | null | undefined): string {
  if (colors === null || colors === undefined || colors.length < 2) {
    return "Default";
  }
  const primary = (colors[0] ?? 0).toString(16).padStart(6, "0");
  const accent = (colors[1] ?? 0).toString(16).padStart(6, "0");
  return `#${primary} · #${accent}`;
}

function base64ImageUrl(b64: string): string {
  const mime = b64.startsWith("R0lGOD")
    ? "image/gif"
    : b64.startsWith("/9j/")
      ? "image/jpeg"
      : b64.startsWith("UklGR")
        ? "image/webp"
        : "image/png";
  return `data:${mime};base64,${b64}`;
}

/** Merge unsaved edits onto a base Look so ProfileCard previews changes before saving. */
export function mergePreviewLook(
  base: Look,
  edit: LiveEdit | SnapshotEdit | MemberEdit,
  options?: ProfileOptions,
  tags?: TaggedGuild[],
): Look {
  let avatar_url = base.avatar_url;
  if ("avatar" in edit && edit.avatar !== undefined) {
    avatar_url = edit.avatar === null ? null : base64ImageUrl(edit.avatar);
  } else if ("avatar_id" in edit && edit.avatar_id !== undefined && options !== undefined) {
    avatar_url = options.recent_avatars.find((a) => a.id === edit.avatar_id)?.url ?? avatar_url;
  }

  let banner_url = base.banner_url;
  if (edit.banner !== undefined) {
    banner_url = edit.banner === null ? null : base64ImageUrl(edit.banner);
  }

  let avatar_decoration_sku_id = base.avatar_decoration_sku_id;
  let avatar_decoration_url = base.avatar_decoration_url;
  if (edit.avatar_decoration_sku_id !== undefined) {
    avatar_decoration_sku_id = edit.avatar_decoration_sku_id;
    if (edit.avatar_decoration_sku_id === null) {
      avatar_decoration_url = null;
    } else {
      const dec = options?.collectibles.decorations.find((d) => d.sku_id === edit.avatar_decoration_sku_id);
      avatar_decoration_url =
        dec?.asset != null
          ? `https://cdn.discordapp.com/avatar-decoration-presets/${dec.asset}.png?size=160&passthrough=true`
          : null;
    }
  }

  let nameplate = base.nameplate;
  if (edit.nameplate_sku_id !== undefined) {
    if (edit.nameplate_sku_id === null) {
      nameplate = null;
    } else {
      const np = options?.collectibles.nameplates.find((n) => n.sku_id === edit.nameplate_sku_id);
      nameplate = {
        sku_id: edit.nameplate_sku_id,
        asset: np?.asset ?? null,
        label: np?.label ?? np?.name ?? null,
        palette: np?.palette ?? null,
        expires_at: null,
      };
    }
  }

  const display_name =
    edit.display_name === undefined
      ? base.display_name
      : {
          font_id: edit.display_name.font_id ?? null,
          effect_id: edit.display_name.effect_id ?? null,
          colors:
            (edit.display_name.font_id ?? null) === null && (edit.display_name.effect_id ?? null) === null
              ? []
              : (edit.display_name.colors ?? []),
        };

  let badge_settings = base.badge_settings;
  if ("badges" in edit && edit.badges !== undefined) {
    badge_settings = edit.badges === null ? null : (edit.badges as Record<string, unknown>);
  }

  let tag = base.tag;
  if ("tag_guild_id" in edit && edit.tag_guild_id !== undefined) {
    const selected = tags?.find((guild) => guild.id === edit.tag_guild_id);
    tag = edit.tag_guild_id === null ? null : {
      guild_id: edit.tag_guild_id,
      text: selected?.tag ?? "Server tag",
      badge_url: selected?.badge_url ?? null,
    };
  }

  return {
    ...base,
    global_name:
      "global_name" in edit && edit.global_name !== undefined
        ? edit.global_name
        : "nick" in edit && edit.nick !== undefined
          ? edit.nick
          : base.global_name,
    bio: edit.bio === undefined ? base.bio : edit.bio,
    pronouns: edit.pronouns === undefined ? base.pronouns : edit.pronouns,
    accent_color:
      "accent_color" in edit && edit.accent_color !== undefined ? edit.accent_color : base.accent_color,
    theme_colors: edit.theme_colors === undefined ? base.theme_colors : edit.theme_colors,
    avatar_url,
    banner_url,
    avatar_decoration_sku_id,
    avatar_decoration_url,
    nameplate,
    display_name,
    profile_effect_id:
      "profile_effect_id" in edit && edit.profile_effect_id !== undefined
        ? edit.profile_effect_id
        : base.profile_effect_id,
    profile_frame_sku_id:
      edit.profile_frame_sku_id === undefined ? base.profile_frame_sku_id : edit.profile_frame_sku_id,
    typing_indicator: "typing_indicator" in edit && edit.typing_indicator !== undefined
      ? edit.typing_indicator && { ...edit.typing_indicator }
      : base.typing_indicator,
    badge_settings,
    tag,
  };
}

/** ProfileCard with a Preview / Before toggle whenever there are unsaved changes. */
export function PreviewCard({
  base,
  preview,
  pending,
  title,
}: {
  base: Look;
  preview: Look;
  pending: boolean;
  title?: string;
}) {
  const [showBefore, setShowBefore] = useState(false);
  if (!pending && showBefore) setShowBefore(false);
  const showingPreview = pending && !showBefore;
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="preview-disclosure">
      <button type="button" className="preview-toggle" aria-expanded={!collapsed} onClick={() => setCollapsed(!collapsed)}>
        Profile preview <span aria-hidden="true">{collapsed ? "＋" : "−"}</span>
      </button>
      <div className="preview-content" data-collapsed={collapsed}>
        <Stack gap={8}>
          {pending && (
            <Stack direction="horizontal" justify="space-between" align="center" gap={8} wrap>
              <span className="tag-pill">{showingPreview ? "Live preview" : "Before edits"}</span>
              <Stack direction="horizontal" gap={4} wrap>
                <Button
                  size="xs"
                  variant={showingPreview ? "primary" : "secondary"}
                  text="Preview"
                  onClick={() => setShowBefore(false)}
                />
                <Button
                  size="xs"
                  variant={showingPreview ? "secondary" : "primary"}
                  text="Before"
                  onClick={() => setShowBefore(true)}
                />
              </Stack>
            </Stack>
          )}
          {!collapsed && <ProfileCard look={showingPreview ? preview : base} {...(title === undefined ? {} : { title })} />}
        </Stack>
      </div>
    </div>
  );
}
