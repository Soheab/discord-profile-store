import { shopAsset } from "./ProfileCard.tsx";
import { Button, Checkbox, Select, Stack, Text, TextInput } from "@discord-mana/components";
import { useId, useState } from "react";

import { appPath, fileToBase64 } from "../api/client.ts";
import { useCatalog } from "../api/hooks.ts";
import type { BadgeOption, BadgeSettingsInput, CollectibleOption, ProfileEffectOption, StyleInput, TypingEmojiInput, TypingIndicatorInput } from "../api/schema.ts";

const toHex = (color: number) => `#${color.toString(16).padStart(6, "0")}`;
const fromHex = (value: string) => Number.parseInt(value.replace("#", ""), 16);
const SLOT_IDS = ["slot-1", "slot-2", "slot-3", "slot-4", "slot-5", "slot-6", "slot-7", "slot-8"] as const;

const randomColor = () => Math.floor(Math.random() * 0x1000000);

function randomItem<T>(options: readonly T[]): T | undefined {
  return options[Math.floor(Math.random() * options.length)];
}

function randomStyleOption<T extends { id: number; deprecated?: boolean }>(options: readonly T[]) {
  return randomItem(options.filter((option) => !option.deprecated));
}

const surpriseEmojis = ["✨", "🌙", "💫", "🌈", "⭐", "🎵", "🫧", "🌻"];

export function SurpriseColorButton({ onChange }: { onChange: (color: string) => void }) {
  return <Button variant="secondary" size="xs" text="Surprise me" onClick={() => onChange(toHex(randomColor()))} />;
}

function previewAccessory(url: string | null, wide = false) {
  return url === null ? {} : {
    leading: (
      <img
        key={url}
        src={appPath(url)}
        alt=""
        className={wide ? "collectible-preview collectible-preview-wide" : "collectible-preview"}
        loading="lazy"
        onError={(event) => { event.currentTarget.hidden = true; }}
      />
    ),
  };
}

export function collectibleOption(item: CollectibleOption, kind: "decoration" | "nameplate" | "frame") {
  const layers = item.frame?.layers;
  const layer = layers?.find((part) => part.anchor === "top") ?? layers?.[0];
  const url = kind === "frame" && layer
    ? `https://cdn.discordapp.com/media/v1/collectibles-shop/${item.sku_id}/${encodeURIComponent(layer.id)}/static`
    : item.static_image_url ?? shopAsset(item.sku_id, "static");
  return { id: item.sku_id, label: item.name, value: item.sku_id, ...previewAccessory(url, kind !== "decoration") };
}

export function profileEffectOption(item: ProfileEffectOption) {
  return {
    id: item.id,
    label: item.name,
    value: item.id,
    ...(item.description === null ? {} : { description: item.description }),
    ...previewAccessory(item.preview_url ?? item.static_url ?? item.animated_url),
  };
}

/** A picker over numeric ids that also shows a value we don't know, instead of hiding it. */
function IdSelect({
  label,
  value,
  options,
  onChange,
  disabled = false,
}: {
  label: string;
  value: number | null;
  options: { id: number; label: string; deprecated?: boolean }[];
  onChange: (value: number | null) => void;
  disabled?: boolean;
}) {
  const visible = options.filter((option) => option.deprecated !== true || option.id === value);
  const known = value === null || visible.some((option) => option.id === value);
  const items = [
    ...visible.map((option) => ({
      id: String(option.id),
      label: option.deprecated === true ? `${option.label} (retired)` : option.label,
      value: option.id,
    })),
    ...(known ? [] : [{ id: String(value), label: `Unknown (${value})`, value: value ?? 0 }]),
  ];
  return (
    <Select
      label={label}
      selectionMode="single"
      clearable
      placeholder="Default"
      disabled={disabled}
      options={items}
      value={value}
      onSelectionChange={(next) => onChange(next ?? null)}
    />
  );
}

/** Primary and accent Nitro profile theme colours, or null for Discord's default. */
export function ThemeColorsEditor({
  value,
  onChange,
  disabled = false,
}: {
  value: number[] | null;
  onChange: (value: number[] | null) => void;
  disabled?: boolean;
}) {
  const hasColors = value !== null && value.length >= 2;
  const primary = hasColors ? (value[0] ?? 0x5865f2) : 0x5865f2;
  const accent = hasColors ? (value[1] ?? 0x2b2d31) : 0x2b2d31;

  const surprise = (
    <Button
      variant="secondary"
      size="xs"
      text="Surprise me"
      disabled={disabled}
      onClick={() => onChange([randomColor(), randomColor()])}
    />
  );

  if (!hasColors) {
    return (
      <Stack direction="horizontal" gap={8} align="center" wrap>
        <Text variant="body-sm/normal" color="text-muted">
          Using Discord&apos;s default theme colours.
        </Text>
        <Button
          variant="secondary"
          size="sm"
          text="Customise colours"
          disabled={disabled}
          onClick={() => onChange([primary, accent])}
        />
        {surprise}
      </Stack>
    );
  }

  return (
    <Stack direction="horizontal" gap={16} align="center" wrap>
      <label className="inline-field">
        <Text variant="body-sm/medium">Primary</Text>
        <input
          type="color"
          aria-label="Primary theme colour"
          value={toHex(primary)}
          disabled={disabled}
          onChange={(event) => onChange([fromHex(event.target.value), accent])}
        />
      </label>
      <label className="inline-field">
        <Text variant="body-sm/medium">Accent</Text>
        <input
          type="color"
          aria-label="Accent theme colour"
          value={toHex(accent)}
          disabled={disabled}
          onChange={(event) => onChange([primary, fromHex(event.target.value)])}
        />
      </label>
      {surprise}
      <Button
        variant="secondary"
        size="xs"
        text="Reset to default"
        disabled={disabled}
        onClick={() => onChange(null)}
      />
    </Stack>
  );
}

/** Font, effect and up to the effect's number of colours. */
export function StyleEditor({
  value,
  onChange,
  disabled = false,
}: {
  value: StyleInput;
  onChange: (value: StyleInput) => void;
  disabled?: boolean;
}) {
  const catalog = useCatalog();
  if (catalog.data === undefined) {
    return null;
  }
  const { fonts, effects, max_display_name_colors: maxColors } = catalog.data;
  const effect = effects.find((option) => option.id === value.effect_id);
  const allowed = effect?.max_colors ?? maxColors;
  const colors = value.colors ?? [];

  return (
    <Stack gap={12}>
      <div className="grid-2">
        <IdSelect
          label="Font"
          value={value.font_id ?? null}
          options={fonts}
          disabled={disabled}
          onChange={(font_id) =>
            onChange({
              ...value,
              font_id,
              ...(font_id === null && (value.effect_id ?? null) === null ? { colors: [] } : {}),
            })
          }
        />
        <IdSelect
          label="Effect"
          value={value.effect_id ?? null}
          options={effects}
          disabled={disabled}
          onChange={(effect_id) => {
            const max = effects.find((option) => option.id === effect_id)?.max_colors ?? maxColors;
            const nextColors =
              effect_id === null && (value.font_id ?? null) === null ? [] : colors.slice(0, max);
            onChange({ ...value, effect_id, colors: nextColors });
          }}
        />
      </div>
      <div>
        <Text variant="body-sm/medium">Colours ({colors.length} of {allowed})</Text>
        <div className="colors">
          {colors.map((color, index) => (
            <span key={SLOT_IDS[index] ?? toHex(color)} className="color-chip">
              <input
                type="color"
                aria-label={`Colour ${index + 1}`}
                value={toHex(color)}
                disabled={disabled}
                onChange={(event) =>
                  onChange({ ...value, colors: colors.map((c, i) => (i === index ? fromHex(event.target.value) : c)) })
                }
              />
              <Button
                variant="icon-only"
                size="xs"
                text="✕"
                aria-label={`Remove colour ${index + 1}`}
                disabled={disabled}
                onClick={() => onChange({ ...value, colors: colors.filter((_, i) => i !== index) })}
              />
            </span>
          ))}
          <Button
            variant="secondary"
            size="xs"
            text="Surprise me"
            disabled={disabled || ![...fonts, ...effects].some((option) => !option.deprecated)}
            onClick={() => {
              const font = randomStyleOption(fonts);
              const nextEffect = randomStyleOption(effects);
              onChange({
                ...value,
                font_id: font?.id ?? null,
                effect_id: nextEffect?.id ?? null,
                colors: Array.from({ length: nextEffect?.max_colors ?? maxColors }, randomColor),
              });
            }}
          />
          {colors.length < allowed && (
            <Button
              variant="secondary"
              size="sm"
              text="Add colour"
              disabled={disabled}
              onClick={() => onChange({ ...value, colors: [...colors, 0x5865f2] })}
            />
          )}
          {((value.font_id ?? null) !== null || (value.effect_id ?? null) !== null || colors.length > 0) && (
            <Button
              variant="secondary"
              size="xs"
              text="Reset to default"
              disabled={disabled}
              onClick={() => onChange({ font_id: null, effect_id: null, colors: [] })}
            />
          )}
        </div>
      </div>
    </Stack>
  );
}

function emojiText(emoji: TypingEmojiInput): string {
  return emoji.unicode_emoji ?? emoji.custom_emoji_id ?? "";
}

function parseEmoji(text: string, animated: boolean): TypingEmojiInput {
  const trimmed = text.trim();
  return /^\d{1,20}$/.test(trimmed) ? { custom_emoji_id: trimmed, animated } : { unicode_emoji: trimmed };
}

/**
 * The typing indicator: three emojis (or none), an animation and a suggestion.
 *
 * Discord may ignore it for some accounts; the server reports that after saving.
 */
export function TypingEditor({
  value,
  onChange,
}: {
  value: TypingIndicatorInput | null;
  onChange: (value: TypingIndicatorInput | null) => void;
}) {
  const catalog = useCatalog();
  const current = value ?? {};
  const count = catalog.data?.typing_emoji_count ?? 3;
  const emojis = current.emojis ?? [];
  const [texts, setTexts] = useState<string[]>(() =>
    Array.from({ length: count }, (_, i) => (emojis[i] === undefined ? "" : emojiText(emojis[i]))),
  );
  const filled = texts.every((text) => text.trim() !== "");
  const empty = texts.every((text) => text.trim() === "");

  const updateEmoji = (index: number, text: string) => {
    const next = texts.map((t, i) => (i === index ? text : t));
    setTexts(next);
    if (next.every((t) => t.trim() !== "")) {
      onChange({ ...current, emojis: next.map((t, i) => parseEmoji(t, emojis[i]?.animated ?? false)) });
    } else if (next.every((t) => t.trim() === "")) {
      onChange({ ...current, emojis: [] });
    }
  };

  return (
    <Stack gap={12}>
      <div className="grid-3">
        {texts.map((text, index) => (
          <TextInput
            key={SLOT_IDS[index] ?? "slot"}
            label={`Emoji ${index + 1}`}
            placeholder="😀 or emoji id"
            value={text}
            maxLength={32}
            onChange={(next) => updateEmoji(index, next)}
          />
        ))}
      </div>
      {!filled && !empty && (
        <Text variant="body-xs/normal" color="text-feedback-warning">
          Fill in all {count} emojis, or leave them all empty.
        </Text>
      )}
      <div className="grid-2">
        <IdSelect
          label="Animation"
          value={current.animation ?? 0}
          options={catalog.data?.typing_animations ?? []}
          onChange={(animation) => onChange({ ...current, animation: animation ?? 0 })}
        />
        <IdSelect
          label="Suggestion"
          value={current.typing_suggestion ?? 0}
          options={catalog.data?.typing_suggestions ?? []}
          onChange={(typing_suggestion) => onChange({ ...current, typing_suggestion: typing_suggestion ?? 0 })}
        />
      </div>
      <Stack direction="horizontal" gap={8} wrap>
        <Button
          variant="secondary"
          size="sm"
          text="Surprise me"
          disabled={catalog.data === undefined}
          onClick={() => {
            if (catalog.data === undefined) return;
            const next = Array.from({ length: count }, () => randomItem(surpriseEmojis) ?? "✨");
            setTexts(next);
            onChange({
              ...current,
              emojis: next.map((unicode_emoji) => ({ unicode_emoji })),
              animation: randomStyleOption(catalog.data.typing_animations)?.id ?? 0,
              typing_suggestion: randomStyleOption(catalog.data.typing_suggestions)?.id ?? 0,
            });
          }}
        />
        <Button
          variant="secondary"
          size="sm"
          text="Reset to Discord's default"
          onClick={() => {
            setTexts(texts.map(() => ""));
            onChange(null);
          }}
        />
      </Stack>
    </Stack>
  );
}

/** Badge order and visibility: drag or move visible badges up and down, hide or show them. */
export function BadgeEditor({
  badges,
  onChange,
  disabled = false,
}: {
  badges: BadgeOption[];
  onChange: (badges: BadgeOption[]) => void;
  disabled?: boolean;
}) {
  const [dragging, setDragging] = useState<number | null>(null);

  if (badges.length === 0) {
    return (
      <Text variant="body-sm/normal" color="text-muted">
        This account has no badges.
      </Text>
    );
  }

  const visible = badges.filter((badge) => !badge.hidden);
  const hidden = badges.filter((badge) => badge.hidden);
  const ordered = [...visible, ...hidden];
  const canReorder = !disabled && visible.length > 1;

  const reorderVisible = (from: number, to: number) => {
    if (from === to || from < 0 || to < 0 || from >= visible.length || to >= visible.length) {
      return;
    }
    const nextVisible = [...visible];
    const [item] = nextVisible.splice(from, 1);
    if (item !== undefined) {
      nextVisible.splice(to, 0, item);
      onChange([...nextVisible, ...hidden]);
    }
  };

  const toggleHidden = (badge: BadgeOption, nextHidden: boolean) => {
    if (nextHidden) {
      onChange([
        ...visible.filter((b) => b.id !== badge.id),
        { ...badge, hidden: true },
        ...hidden,
      ]);
    } else {
      onChange([
        ...visible,
        { ...badge, hidden: false },
        ...hidden.filter((b) => b.id !== badge.id),
      ]);
    }
  };

  return (
    <ol className="badge-list">
      {ordered.map((badge, index) => {
        const movable = canReorder && !badge.hidden;
        return (
          <li
            key={badge.id}
            className={[badge.hidden ? "badge-hidden" : "", dragging === index ? "badge-dragging" : ""]
              .filter(Boolean)
              .join(" ") || undefined}
          >
            <div
              className="badge-row"
              draggable={movable}
              onDragStart={(event) => {
                if (!movable) {
                  return;
                }
                setDragging(index);
                event.dataTransfer.effectAllowed = "move";
                event.dataTransfer.setData("text/plain", String(index));
              }}
              onDragOver={(event) => {
                if (movable && dragging !== null) {
                  event.preventDefault();
                  event.dataTransfer.dropEffect = "move";
                }
              }}
              onDrop={(event) => {
                event.preventDefault();
                if (movable && dragging !== null) {
                  reorderVisible(dragging, index);
                }
                setDragging(null);
              }}
              onDragEnd={() => setDragging(null)}
            >
              {movable && (
                <span className="badge-handle" aria-hidden="true">
                  ⋮⋮
                </span>
              )}
              {badge.icon_url === null ? <span className="badge-icon" /> : <img className="badge-icon" src={badge.icon_url} alt="" />}
              <div className="badge-name">
                <Text variant="body-sm/semibold">{badge.name}</Text>
                {badge.description !== null && (
                  <Text variant="body-xs/normal" color="text-muted" lineClamp={1}>
                    {badge.description}
                  </Text>
                )}
              </div>
              {movable && (
                <>
                  <Button
                    variant="secondary"
                    size="xs"
                    text="↑"
                    aria-label={`Move ${badge.name} up`}
                    disabled={index === 0}
                    onClick={() => reorderVisible(index, index - 1)}
                  />
                  <Button
                    variant="secondary"
                    size="xs"
                    text="↓"
                    aria-label={`Move ${badge.name} down`}
                    disabled={index === visible.length - 1}
                    onClick={() => reorderVisible(index, index + 1)}
                  />
                </>
              )}
              <Checkbox
                label="Hidden"
                checked={badge.hidden}
                disabled={disabled}
                onChange={(nextHidden) => toggleHidden(badge, nextHidden)}
              />
            </div>
          </li>
        );
      })}
    </ol>
  );
}

/** Turn the editor's list back into what the API takes. */
export function badgeSettings(badges: BadgeOption[]): BadgeSettingsInput {
  return {
    display_order: badges.filter((badge) => !badge.hidden).map((badge) => badge.id),
    hidden_badges: badges.filter((badge) => badge.hidden).map((badge) => badge.id),
  };
}

/** Name badges from stored settings, enriching with live icons/descriptions when available. */
export function badgesFromSettings(
  settings: Record<string, unknown> | null,
  known: { id: number; label: string }[],
  liveBadges: BadgeOption[] = [],
) {
  const ids = (key: string) => {
    const value = settings?.[key];
    return Array.isArray(value) ? value.filter((v): v is number => typeof v === "number") : [];
  };
  const liveById = new Map(liveBadges.map((badge) => [badge.id, badge]));
  const build = (id: number, hidden: boolean): BadgeOption => {
    const live = liveById.get(id);
    return {
      id,
      name: live?.name ?? known.find((badge) => badge.id === id)?.label ?? `Badge ${id}`,
      description: live?.description ?? null,
      icon_url: live?.icon_url ?? null,
      hidden,
    };
  };
  return [
    ...ids("display_order").map((id) => build(id, false)),
    ...ids("hidden_badges").map((id) => build(id, true)),
  ] satisfies BadgeOption[];
}

/** Pick an image; reports base64, or ``null`` to remove it. */
export function ImageInput({
  label,
  current,
  onChange,
  disabled = false,
  allowRemove = true,
}: {
  label: string;
  current: string | null;
  onChange: (value: string | null | undefined) => void;
  disabled?: boolean;
  allowRemove?: boolean;
}) {
  const inputId = useId();
  const [preview, setPreview] = useState<string | null>(null);
  const [removed, setRemoved] = useState(false);
  const shown = removed ? null : (preview ?? current);

  return (
    <div className="image-input">
      <label className="visually-hidden" htmlFor={inputId}>
        <Text variant="body-sm/medium">{label}</Text>
      </label>
      {shown !== null && <img src={appPath(shown)} alt="" className="image-preview" />}
      <Stack direction="horizontal" gap={8} align="center" wrap>
        <input
          id={inputId}
          type="file"
          accept="image/png,image/jpeg,image/gif,image/webp"
          disabled={disabled}
          onChange={async (event) => {
            const file = event.target.files?.[0];
            if (file === undefined) {
              return;
            }
            setPreview(URL.createObjectURL(file));
            setRemoved(false);
            onChange(await fileToBase64(file));
          }}
        />
        {allowRemove && shown !== null && (
          <Button
            variant="critical-secondary"
            size="xs"
            text="Remove"
            disabled={disabled}
            onClick={() => {
              setRemoved(true);
              onChange(null);
            }}
          />
        )}
        {(preview !== null || removed) && (
          <Button
            variant="secondary"
            size="xs"
            text="Undo"
            onClick={() => {
              setPreview(null);
              setRemoved(false);
              onChange(undefined);
            }}
          />
        )}
      </Stack>
    </div>
  );
}
