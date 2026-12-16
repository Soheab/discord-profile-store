import { useContext, useMemo, useState } from "react";
import {
  Nameplate,
  ProfileFrame,
  UserNameWithEffects,
  getProfileFrameStyle,
  DisplayNameEffectDisplayTypes,
} from "@discord-mana/messages";
import { AccessibilityPreferencesContext, Text } from "@discord-mana/components";
import { useQuery } from "@tanstack/react-query";

import { api, appPath } from "../api/client.ts";
import { keys, useCatalog, useSession } from "../api/hooks.ts";
import type { CollectibleOption, Look, ProfileEffectOption, TypingIndicatorInput } from "../api/schema.ts";

const hex = (color: number) => `#${color.toString(16).padStart(6, "0")}`;

export function shopAsset(sku: string, format: "animated" | "static" | "video") {
  return `https://cdn.discordapp.com/media/v1/collectibles-shop/${encodeURIComponent(sku)}/${format}`;
}

type MediaSource = { url: string; video?: boolean };

function CollectibleMedia({ sources, className, playback = 0 }: {
  sources: MediaSource[];
  className: string;
  playback?: number;
}) {
  const [failed, setFailed] = useState<string[]>([]);
  const source = sources.find(({ url, video }) => !failed.includes(`${url}:${!!video}`));
  if (!source) return null;

  const key = `${source.url}:${!!source.video}`;
  const onError = () => setFailed((previous) => [...previous, key]);
  let src = appPath(source.url);
  if (playback && !source.video && /^https:\/\/(cdn\.discordapp\.com|media\.discordapp\.net)\//.test(src)) {
    const replayUrl = new URL(src);
    replayUrl.searchParams.set("previewReplay", String(playback));
    src = replayUrl.href;
  }
  return source.video
    ? <video key={key} className={className} src={src} autoPlay muted loop playsInline aria-hidden="true" onError={onError} />
    : <img key={key} className={className} src={src} alt="" onError={onError} />;
}

function Decoration({ look, item, animate, playback }: {
  look: Look;
  item: CollectibleOption | undefined;
  animate: boolean;
  playback: number;
}) {
  const sku = look.avatar_decoration_sku_id;
  const preset = look.avatar_decoration_url;
  const staticUrl = item?.static_image_url ?? (sku ? shopAsset(sku, "static") : preset);
  const sources: MediaSource[] = [];
  if (animate) {
    if (sku) {
      sources.push({ url: `/api/preview/decoration/${encodeURIComponent(sku)}` }, { url: shopAsset(sku, "animated") });
    }
    if (item?.animated_image_url) {
      const url = item.animated_image_url;
      if (/\.(webm|mp4)(?:[?#]|$)/i.test(url)) {
        sources.push({ url, video: true });
      } else {
        sources.push({ url }, { url, video: true });
      }
    }
    if (preset) sources.push({ url: preset });
  }
  if (staticUrl) sources.push({ url: staticUrl });
  return <CollectibleMedia sources={sources} className="profile-decoration" playback={playback} />;
}

function NameplateAnimation({ plate, item }: { plate: NonNullable<Look["nameplate"]>; item: CollectibleOption | undefined }) {
  const sources: MediaSource[] = [];
  if (item?.animated_image_url) {
    sources.push({ url: item.animated_image_url, video: true }, { url: item.animated_image_url });
  }
  if (plate.asset) {
    const path = plate.asset.split("/").filter(Boolean).map(encodeURIComponent).join("/");
    sources.push({ url: `https://cdn.discordapp.com/assets/collectibles/${path}/animated.webm`, video: true });
  }
  sources.push({ url: shopAsset(plate.sku_id, "video"), video: true }, { url: shopAsset(plate.sku_id, "animated") });
  return <CollectibleMedia sources={sources} className="profile-nameplate-animation" />;
}

function EffectPreview({ effect, animate }: { effect: ProfileEffectOption; animate: boolean }) {
  const layers = effect.layers ?? [];
  const [unavailable, setUnavailable] = useState<number[]>([]);
  const still = effect.static_url ?? effect.preview_url;
  if (!animate || !layers.length || unavailable.length === layers.length) {
    const sources = [...new Set([...(animate ? [effect.animated_url, effect.preview_url] : []), still])]
      .filter((url): url is string => !!url).map((url) => ({ url }));
    return <CollectibleMedia className="profile-effect" sources={sources} />;
  }

  return (
    <div className="profile-effect" aria-hidden="true">
      {layers.map((layer, index) => {
        if (unavailable.includes(index)) return null;

        const duration = Math.max(1, layer.duration);
        const period = duration + (layer.loop ? Math.max(0, layer.loopDelay ?? 0) : 0);
        const x = layer.position?.x ?? 0;
        const y = layer.position?.y ?? 0;
        return (
          <img
            key={`${layer.src}:${layer.start}:${layer.zIndex}`}
            src={appPath(layer.src)}
            alt=""
            style={{
              position: "absolute",
              opacity: 0,
              left: `${x / 3}%`,
              top: y,
              width: layer.width > 0 ? `${layer.width / 3}%` : undefined,
              zIndex: layer.zIndex,
            }}
            onError={() => setUnavailable((previous) => previous.includes(index) ? previous : [...previous, index])}
            onLoad={(event) => {
              const image = event.currentTarget;
              image.getAnimations().forEach((animation) => animation.cancel());
              image.animate([
                { opacity: 1, offset: 0, easing: "step-end" },
                { opacity: layer.loop && period === duration ? 1 : 0, offset: duration / period },
                { opacity: layer.loop && period === duration ? 1 : 0, offset: 1 },
              ], {
                duration: period,
                delay: Math.max(0, layer.start ?? 0),
                iterations: layer.loop ? Infinity : 1,
              });
            }}
          />
        );
      })}
    </div>
  );
}

function themeCardStyle(look: Look) {
  if (look.theme_colors === null || look.theme_colors.length < 2) {
    return undefined;
  }
  const primary = hex(look.theme_colors[0] ?? 0);
  const accent = hex(look.theme_colors[1] ?? 0);
  return {
    background: `linear-gradient(180deg, ${primary}33 0%, ${accent}33 100%), var(--background-base-lowest, #18191c)`,
    borderColor: primary,
  };
}

/** A Discord-like preview of a profile, live or saved. */
export function ProfileCard({ look, title }: { look: Look; title?: string }) {
  const session = useSession();
  const catalog = useCatalog();
  const liveBadges = useQuery({
    queryKey: keys.currentBadges,
    queryFn: api.currentBadges,
    enabled: session.data?.discord_connected === true && look.badge_settings !== null,
  });
  const { reducedMotion } = useContext(AccessibilityPreferencesContext);
  const options = useQuery({
    queryKey: keys.currentOptions,
    queryFn: api.currentOptions,
    enabled: session.data?.discord_connected === true && !!(look.profile_effect_id || look.profile_frame_sku_id || look.avatar_decoration_sku_id || look.nameplate),
  });
  const items = options.data?.collectibles;
  const decoration = items?.decorations.find((candidate) => candidate.sku_id === look.avatar_decoration_sku_id);
  const effect = items?.profile_effects.find((candidate) =>
    candidate.id === look.profile_effect_id || candidate.sku_id === look.profile_effect_id);
  const [playback, setPlayback] = useState(0);
  const item = items?.profile_frames?.find((candidate) => candidate.sku_id === look.profile_frame_sku_id);
  const frame =
    item?.frame?.layers?.length && item.frame.inner_width > 0
      ? { ...item.frame, label: item.name, sku_id: item.sku_id }
      : null;
  const { profileFrameStyle, profileFrameClassName } = getProfileFrameStyle(frame);
  const { font_id, effect_id, colors } = look.display_name;
  const styles = useMemo(
    () =>
      font_id || effect_id || colors.length ? { font_id: font_id ?? 11, effect_id: effect_id ?? 1, colors } : null,
    [font_id, effect_id, colors],
  );
  const plate = look.nameplate;
  const typing = look.typing_indicator as TypingIndicatorInput | null;
  const verb = catalog.data?.typing_suggestions.find((v) => v.id === typing?.typing_suggestion)?.label ?? "typing";
  const name = look.global_name ?? look.username ?? title ?? "Unnamed";

  const displayOrder = Array.isArray(look.badge_settings?.["display_order"])
    ? look.badge_settings["display_order"].filter((v): v is number => typeof v === "number")
    : null;
  const liveById = new Map((liveBadges.data?.badges ?? []).map((b) => [b.id, b]));
  const cardBadges =
    displayOrder !== null && liveById.size > 0
      ? displayOrder
          .map((id) => liveById.get(id))
          .filter((b): b is NonNullable<typeof b> => b !== undefined && b.icon_url !== null)
          .map((b) => ({ key: String(b.id), src: b.icon_url ?? "", label: b.name }))
      : look.badges.map((b) => ({
          key: b.id,
          src: `https://cdn.discordapp.com/badge-icons/${b.icon}.png`,
          label: b.description,
        }));

  return (
    <div
      className="profile-preview"
    >
      <div
        className={profileFrameClassName}
        style={
          frame
            ? {
                ...profileFrameStyle,
                margin: [frame.overflow_top, frame.overflow_horizontal, frame.overflow_bottom]
                  .map((size) => `${(100 * size) / (frame.inner_width + 2 * frame.overflow_horizontal)}%`)
                  .join(" "),
              }
            : undefined
        }
      >
        {frame && <ProfileFrame key={frame.sku_id} frame={frame} isPreview />}
        <article className="profile-card" style={themeCardStyle(look)} aria-label={`Profile preview: ${name}`}>
          {effect && <EffectPreview key={`${effect.id}:${playback}`} effect={effect}
            animate={!reducedMotion.enabled} />}
          <div
            className="profile-banner"
            style={
              look.banner_url === null
                ? { backgroundColor: look.accent_color ?? "var(--background-brand)" }
                : { backgroundImage: `url("${appPath(look.banner_url)}")` }
            }
          />
          <div className="profile-avatar">
            {look.avatar_url === null ? (
              <div className="profile-avatar-empty" />
            ) : (
              <img src={appPath(look.avatar_url)} alt="" width={80} height={80} />
            )}
            <Decoration key={`${look.avatar_decoration_sku_id}:${playback}`} look={look} item={decoration} playback={playback} animate={!reducedMotion.enabled} />
          </div>
          <div className="profile-body">
            <Text variant="heading-lg/semibold">
              <UserNameWithEffects
                userName={name}
                displayNameStyles={styles}
                inProfile
                loop
                shouldWrap
                effectDisplayType={DisplayNameEffectDisplayTypes.ANIMATED}
              />
            </Text>
            <Text variant="body-sm/normal" color="text-muted">
              {look.username === null ? "" : `@${look.username}`}
              {look.pronouns === null ? "" : ` · ${look.pronouns}`}
              {look.tag && (
                <span className="profile-tag">
                  {look.tag.badge_url && <img src={appPath(look.tag.badge_url)} alt="" width={14} height={14} />}
                  {look.tag.text ?? "Server tag"}
                </span>
              )}
            </Text>
            {cardBadges.length > 0 && (
              <div className="profile-badges">
                {cardBadges.map((badge) => (
                  <img
                    key={badge.key}
                    src={badge.src}
                    alt={badge.label}
                    title={badge.label}
                    width={22}
                    height={22}
                  />
                ))}
              </div>
            )}
            {look.bio !== null && look.bio !== "" && (
              <Text variant="body-sm/normal" className="profile-bio">
                {look.bio}
              </Text>
            )}
          </div>
        </article>
      </div>
      {!reducedMotion.enabled && (effect || look.avatar_decoration_url || look.avatar_decoration_sku_id) && (
        <button type="button" className="link-button profile-replay" onClick={() => setPlayback((value) => value + 1)}>
          Replay animations
        </button>
      )}
      {item && !frame && <Text variant="body-xs/normal">{item.name} · Frame artwork unavailable</Text>}
      {plate && (
        <div className="profile-nameplate">
          <Nameplate
            placement="preview"
            nameplate={{
              sku_id: plate.sku_id,
              asset: plate.asset ?? "",
              label: plate.label ?? "",
              palette: plate.palette ?? "white",
            }}
          />
          {!reducedMotion.enabled && (
            <NameplateAnimation key={plate.sku_id} plate={plate}
              item={items?.nameplates.find((candidate) => candidate.sku_id === plate.sku_id)} />
          )}
          <div className="plate-member">
            {look.avatar_url && <img src={appPath(look.avatar_url)} alt="" width={32} height={32} />}
            <UserNameWithEffects userName={name} displayNameStyles={styles} />
          </div>
        </div>
      )}
      {typing && (
        <div className="profile-typing" data-motion={typing.animation ?? 0}>
          {[0, 1, 2].map((index) => {
            const emoji = typing.emojis?.[index];
            return (
              <span key={index}>
                {emoji?.custom_emoji_id ? (
                  <img
                    width={16}
                    height={16}
                    alt=""
                    src={`https://cdn.discordapp.com/emojis/${emoji.custom_emoji_id}.${emoji.animated && !reducedMotion.enabled ? "gif" : "png"}`}
                  />
                ) : (
                  emoji?.unicode_emoji || "●"
                )}
              </span>
            );
          })}
          <strong>{name}</strong> is {verb}…
        </div>
      )}
    </div>
  );
}
