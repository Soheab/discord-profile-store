import type { BadgeOption, Look, ProfileChange } from "../api/schema.ts";

export interface DemoSnapshot {
  id: string;
  name: string;
  tagline: string;
  updatedAt: string;
  look: Look;
}

export interface DemoServer {
  id: string;
  name: string;
  initials: string;
  accent: string;
  look: Look;
}

export interface DemoTagOption {
  id: string;
  tag: string;
  name: string;
}

export interface DemoCollectible {
  sku_id: string;
  label: string;
  palette: string;
}

function svgUri(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function avatarSvg(bg1: string, bg2: string, accent: string, symbol: string): string {
  return svgUri(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">` +
      `<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">` +
      `<stop offset="0%" stop-color="${bg1}"/><stop offset="100%" stop-color="${bg2}"/>` +
      `</linearGradient></defs>` +
      `<rect width="120" height="120" fill="url(#g)"/>` +
      `<circle cx="92" cy="28" r="34" fill="${accent}" opacity="0.22"/>` +
      `<circle cx="26" cy="96" r="28" fill="#ffffff" opacity="0.1"/>` +
      `<text x="60" y="72" text-anchor="middle" font-family="system-ui,sans-serif" font-size="44" font-weight="700" fill="#ffffff">${symbol}</text>` +
      `</svg>`,
  );
}

function bannerSvg(c1: string, c2: string, c3: string, orb: string): string {
  return svgUri(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 200" preserveAspectRatio="xMidYMid slice">` +
      `<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1">` +
      `<stop offset="0%" stop-color="${c1}"/><stop offset="55%" stop-color="${c2}"/><stop offset="100%" stop-color="${c3}"/>` +
      `</linearGradient></defs>` +
      `<rect width="600" height="200" fill="url(#b)"/>` +
      `<circle cx="485" cy="46" r="95" fill="${orb}" opacity="0.26"/>` +
      `<circle cx="115" cy="170" r="110" fill="#ffffff" opacity="0.08"/>` +
      `<path d="M0 160 Q180 110 360 150 T600 130 L600 200 L0 200 Z" fill="#000000" opacity="0.16"/>` +
      `</svg>`,
  );
}

export const DEFAULT_DEMO_PRESET: DemoSnapshot = {
  id: "cozy-night",
  name: "Cozy Night",
  tagline: "Warm twilight tones & gradient name",
  updatedAt: "2026-12-14T21:15:00Z",
  look: {
    username: "alex_dev",
    global_name: "Alex · Late Night",
    avatar_url: avatarSvg("#4c3b8e", "#1f1a3d", "#f4a261", "✦"),
    banner_url: bannerSvg("#1b1636", "#3a2d6b", "#6b3f7d", "#f4a261"),
    avatar_decoration_url: null,
    avatar_decoration_sku_id: null,
    accent_color: "#4c3b8e",
    bio: "Building side projects with lo-fi on repeat.\nTea > coffee after 9pm.",
    pronouns: "they/them",
    note: null,
    tag: { guild_id: "1", text: "COZY", badge_url: null },
    nameplate: { sku_id: "demo-starlight", asset: null, label: "Starlight Drift", palette: "violet", expires_at: null },
    display_name: { font_id: 2, effect_id: 2, colors: [0xf4a261, 0xc77dff] },
    profile_effect_id: null,
    profile_frame_sku_id: null,
    theme_colors: [0x3d3072, 0x1a1630],
    typing_indicator: null,
    badges: [],
    badge_settings: null,
  },
};

const CYBER_PRESET: DemoSnapshot = {
  id: "cyber-neon",
  name: "Cyber Neon",
  tagline: "High-contrast cyan & magenta theme",
  updatedAt: "2026-12-10T18:40:00Z",
  look: {
    username: "alex_dev",
    global_name: "ALEX // 0xFF",
    avatar_url: avatarSvg("#0096c7", "#7209b7", "#4cc9f0", "⚡"),
    banner_url: bannerSvg("#0b132b", "#1d2d6b", "#7209b7", "#4cc9f0"),
    avatar_decoration_url: null,
    avatar_decoration_sku_id: null,
    accent_color: "#00b4d8",
    bio: "Ranked queues, custom keycaps, and shaders.\nDMs open for tournament lobbies.",
    pronouns: "they/them",
    note: null,
    tag: { guild_id: "2", text: "SYNC", badge_url: null },
    nameplate: { sku_id: "demo-neon", asset: null, label: "Neon Pulse", palette: "sky", expires_at: null },
    display_name: { font_id: 4, effect_id: 2, colors: [0x4cc9f0, 0xf72585] },
    profile_effect_id: null,
    profile_frame_sku_id: null,
    theme_colors: [0x0077b6, 0x560bad],
    typing_indicator: null,
    badges: [],
    badge_settings: null,
  },
};

const BOTANICAL_PRESET: DemoSnapshot = {
  id: "botanical",
  name: "Botanical",
  tagline: "Calm forest palette & soft accent",
  updatedAt: "2026-12-02T11:20:00Z",
  look: {
    username: "alex_dev",
    global_name: "Alex",
    avatar_url: avatarSvg("#2d6a4f", "#1b4332", "#95d5b2", "✿"),
    banner_url: bannerSvg("#163327", "#2d6a4f", "#52b788", "#d8f3dc"),
    avatar_decoration_url: null,
    avatar_decoration_sku_id: null,
    accent_color: "#40916c",
    bio: "Sketchbooks, houseplants, and weekend hikes.\nCurrently reading sci-fi.",
    pronouns: "they/them",
    note: null,
    tag: { guild_id: "3", text: "FERN", badge_url: null },
    nameplate: { sku_id: "demo-moss", asset: null, label: "Moss & Dew", palette: "forest", expires_at: null },
    display_name: { font_id: 3, effect_id: 2, colors: [0x95d5b2, 0xe9c46a] },
    profile_effect_id: null,
    profile_frame_sku_id: null,
    theme_colors: [0x2d6a4f, 0x162b22],
    typing_indicator: null,
    badges: [],
    badge_settings: null,
  },
};

export const DEMO_PRESETS: DemoSnapshot[] = [
  DEFAULT_DEMO_PRESET,
  CYBER_PRESET,
  BOTANICAL_PRESET,
  {
    id: "minimal-classic",
    name: "Minimal Classic",
    tagline: "Clean default Discord card style",
    updatedAt: "2026-11-28T09:05:00Z",
    look: {
      username: "alex_dev",
      global_name: "Alex",
      avatar_url: avatarSvg("#5865f2", "#3b44a8", "#ffffff", "A"),
      banner_url: null,
      avatar_decoration_url: null,
      avatar_decoration_sku_id: null,
      accent_color: "#5865f2",
      bio: "Keeping it simple today.",
      pronouns: "they/them",
      note: null,
      tag: null,
      nameplate: null,
      display_name: { font_id: null, effect_id: null, colors: [] },
      profile_effect_id: null,
      profile_frame_sku_id: null,
      theme_colors: null,
      typing_indicator: null,
      badges: [],
      badge_settings: null,
    },
  },
];

export const DEMO_SERVERS: DemoServer[] = [
  {
    id: "game-night",
    name: "Game Night",
    initials: "GN",
    accent: "#5865f2",
    look: {
      ...CYBER_PRESET.look,
      global_name: "Alex (Support Main)",
      bio: "Ready for Friday raids & co-op runs.\nPing me if you need a 5th.",
      tag: { guild_id: "game-night", text: "RAID", badge_url: null },
    },
  },
  {
    id: "art-club",
    name: "Art Club",
    initials: "AC",
    accent: "#40916c",
    look: {
      ...BOTANICAL_PRESET.look,
      global_name: "Alex · Sketches",
      bio: "Sharing WIP illustrations & palette studies.\nCritique always welcome!",
      tag: { guild_id: "art-club", text: "INK", badge_url: null },
    },
  },
];

export const DEMO_TAGS: DemoTagOption[] = [
  { id: "1", tag: "COZY", name: "Late Night Dev" },
  { id: "2", tag: "SYNC", name: "Neon Arcade" },
  { id: "3", tag: "FERN", name: "Sketch Club" },
  { id: "game-night", tag: "RAID", name: "Game Night" },
  { id: "art-club", tag: "INK", name: "Art Club" },
];

export const DEMO_NAMEPLATES: DemoCollectible[] = [
  { sku_id: "demo-starlight", label: "Starlight Drift", palette: "violet" },
  { sku_id: "demo-neon", label: "Neon Pulse", palette: "sky" },
  { sku_id: "demo-moss", label: "Moss & Dew", palette: "forest" },
  { sku_id: "demo-ember", label: "Warm Ember", palette: "crimson" },
];

export const DEMO_FRAMES: { sku_id: string; label: string }[] = [
  { sku_id: "frame-aurora", label: "Aurora Glass" },
  { sku_id: "frame-crt", label: "Retro CRT" },
  { sku_id: "frame-botanical", label: "Pressed Leaves" },
];

export const DEMO_RECENT_AVATARS: { id: string; label: string; url: string }[] = [
  { id: "av-cozy", label: "Cozy twilight avatar", url: avatarSvg("#4c3b8e", "#1f1a3d", "#f4a261", "✦") },
  { id: "av-neon", label: "Cyber neon avatar", url: avatarSvg("#0096c7", "#7209b7", "#4cc9f0", "⚡") },
  { id: "av-botanical", label: "Botanical avatar", url: avatarSvg("#2d6a4f", "#1b4332", "#95d5b2", "✿") },
  { id: "av-classic", label: "Classic blurple avatar", url: avatarSvg("#5865f2", "#3b44a8", "#ffffff", "A") },
];

function badgeSvg(bg: string, symbol: string): string {
  return svgUri(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">` +
      `<rect width="32" height="32" rx="8" fill="${bg}"/>` +
      `<text x="16" y="21" text-anchor="middle" font-family="system-ui,sans-serif" font-size="16" font-weight="700" fill="#ffffff">${symbol}</text>` +
      `</svg>`,
  );
}

export const DEMO_BADGES: BadgeOption[] = [
  { id: 1, name: "Nitro", description: "Subscriber since 2022", icon_url: badgeSvg("#5865f2", "★"), hidden: false },
  { id: 2, name: "HypeSquad Balance", description: "HypeSquad member", icon_url: badgeSvg("#3ba55d", "◆"), hidden: false },
  { id: 3, name: "Active Developer", description: "Built an active app", icon_url: badgeSvg("#00a8fc", "{}"), hidden: false },
  { id: 4, name: "Server Booster", description: "Boosting 2 servers", icon_url: badgeSvg("#eb459e", "▲"), hidden: false },
];

const hex = (color: number) => `#${color.toString(16).padStart(6, "0")}`;

function formatTheme(colors: number[] | null): string | null {
  if (colors === null || colors.length < 2) {
    return null;
  }
  return `${hex(colors[0] ?? 0)} / ${hex(colors[1] ?? 0)}`;
}

function formatNameStyle(look: Look): string | null {
  const { font_id, effect_id, colors } = look.display_name;
  if (font_id === null && effect_id === null && colors.length === 0) {
    return null;
  }
  const parts: string[] = [];
  if (font_id !== null) parts.push(`Font #${font_id}`);
  if (effect_id !== null) parts.push(`Effect #${effect_id}`);
  if (colors.length > 0) parts.push(colors.map(hex).join(" → "));
  return parts.join(" · ");
}

function shortText(value: string | null): string | null {
  if (value === null || value.trim() === "") {
    return null;
  }
  const compact = value.replace(/\s+/g, " ").trim();
  return compact.length > 48 ? `${compact.slice(0, 48)}…` : compact;
}

/** Describe what differs between two Looks, for the local demo diff preview. */
export function diffLooks(applied: Look, draft: Look): ProfileChange[] {
  const changes: ProfileChange[] = [];
  if (applied.global_name !== draft.global_name) {
    changes.push({ field: "Display name", old: applied.global_name, new: draft.global_name });
  }
  if (applied.pronouns !== draft.pronouns) {
    changes.push({ field: "Pronouns", old: applied.pronouns, new: draft.pronouns });
  }
  if (applied.bio !== draft.bio) {
    changes.push({ field: "About me", old: shortText(applied.bio), new: shortText(draft.bio) });
  }
  if (applied.accent_color !== draft.accent_color) {
    changes.push({ field: "Banner colour", old: applied.accent_color, new: draft.accent_color });
  }
  if (applied.avatar_url !== draft.avatar_url) {
    changes.push({
      field: "Avatar",
      old: applied.avatar_url === null ? null : "Current avatar",
      new: draft.avatar_url === null ? null : "Updated avatar",
    });
  }
  if (applied.banner_url !== draft.banner_url) {
    changes.push({
      field: "Banner",
      old: applied.banner_url === null ? null : "Current banner",
      new: draft.banner_url === null ? null : "Updated banner",
    });
  }
  if (formatTheme(applied.theme_colors) !== formatTheme(draft.theme_colors)) {
    changes.push({
      field: "Theme colours",
      old: formatTheme(applied.theme_colors),
      new: formatTheme(draft.theme_colors),
    });
  }
  if (formatNameStyle(applied) !== formatNameStyle(draft)) {
    changes.push({
      field: "Display name style",
      old: formatNameStyle(applied),
      new: formatNameStyle(draft),
    });
  }
  const oldTag = applied.tag?.text ?? null;
  const newTag = draft.tag?.text ?? null;
  if (oldTag !== newTag) {
    changes.push({ field: "Server tag", old: oldTag, new: newTag });
  }
  const oldPlate = applied.nameplate?.label ?? null;
  const newPlate = draft.nameplate?.label ?? null;
  if (oldPlate !== newPlate) {
    changes.push({ field: "Nameplate", old: oldPlate, new: newPlate });
  }
  return changes;
}
