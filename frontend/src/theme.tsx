import { createContext, useContext, useEffect, useLayoutEffect, useMemo, useState, type ReactNode } from "react";
import type { Theme } from "@discord-mana/tokens";

type ThemeChoice = Theme | "glass" | "ocean" | "forest" | "plum";
type Appearance = "system" | "light" | "dark";
type Density = "default" | "compact" | "cozy";
type Motion = "auto" | "reduce";
type TextSize = "normal" | "large" | "larger";
interface Preferences { glassTint: number; theme: ThemeChoice; appearance: Appearance; density: Density; motion: Motion; textSize: TextSize }
const defaults: Preferences = { glassTint: 50, theme: "darker", appearance: "dark", density: "default", motion: "auto", textSize: "normal" };
export const themes: { value: ThemeChoice; label: string; description: string }[] = [
  { value: "glass", label: "Liquid Glass", description: "Floating translucent controls" },
  { value: "light", label: "Light", description: "Light style with a classic dark counterpart" },
  { value: "dark", label: "Ash", description: "A softer dark style" },
  { value: "darker", label: "Dark", description: "The classic dark style" },
  { value: "midnight", label: "Onyx", description: "The darkest style" },
  { value: "ocean", label: "Ocean", description: "Deep blue tones" },
  { value: "forest", label: "Forest", description: "Muted green tones" },
  { value: "plum", label: "Plum", description: "Soft purple tones" },
];
const storageKey = "profile-store-preferences";
function readPreferences(): Preferences {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(storageKey) ?? "null");
    const value = stored !== null && typeof stored === "object" ? stored as Partial<Preferences> : {};
    const oldTheme = localStorage.getItem("profile-store-theme");
    const theme: unknown = value.theme ?? oldTheme;
    const appearance = value.appearance === "system" || value.appearance === "light" || value.appearance === "dark"
      ? value.appearance
      : theme === "system" || theme === "glass" ? "system" : theme === "light" ? "light" : "dark";
    return {
      glassTint: typeof value.glassTint === "number" && Number.isInteger(value.glassTint)
        && value.glassTint >= 0 && value.glassTint <= 100 ? value.glassTint : defaults.glassTint,
      theme: themes.find((item) => item.value === theme)?.value ?? defaults.theme,
      appearance,
      density: value.density === "compact" || value.density === "cozy" ? value.density : defaults.density,
      motion: value.motion === "reduce" ? "reduce" : "auto",
      textSize: value.textSize === "large" || value.textSize === "larger" ? value.textSize : "normal",
    };
  } catch { return defaults; }
}
interface SettingsContext { preferences: Preferences; update: (next: Partial<Preferences>) => void; reset: () => void; resolvedTheme: Theme }
const ThemeContext = createContext<SettingsContext>({ preferences: defaults, update: () => {}, reset: () => {}, resolvedTheme: "darker" });
export function ThemeSettingsProvider({ children }: { children: ReactNode }) {
  const [preferences, setPreferences] = useState<Preferences>(readPreferences);
  const [systemLight, setSystemLight] = useState(() => window.matchMedia("(prefers-color-scheme: light)").matches);
  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: light)");
    const changed = (event: MediaQueryListEvent) => setSystemLight(event.matches);
    media.addEventListener("change", changed);
    return () => media.removeEventListener("change", changed);
  }, []);
  const { theme, appearance, density, motion, textSize } = preferences;
  const isLight = appearance === "system" ? systemLight : appearance === "light";
  const resolvedTheme: Theme = isLight ? "light" : theme === "dark" || theme === "midnight" ? theme : "darker";
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.classList.remove("theme-light", "theme-dark", "theme-darker", "theme-midnight");
    root.classList.add(`theme-${resolvedTheme}`);
    // Retain a base tint for legibility. The midpoint matches the original 69% opacity.
    root.style.setProperty("--glass-opacity", `${38 + preferences.glassTint * 0.62}%`);
    root.dataset["palette"] = theme;
    root.dataset["density"] = density;
    root.dataset["motion"] = motion;
    root.style.colorScheme = resolvedTheme === "light" ? "light" : "dark";
    root.style.fontSize = textSize === "large" ? "112.5%" : textSize === "larger" ? "125%" : "";
    try { localStorage.setItem(storageKey, JSON.stringify(preferences)); } catch { /* Preferences still work for this session. */ }
  }, [preferences, resolvedTheme, theme, density, motion, textSize]);
  const value = useMemo(() => ({ preferences, resolvedTheme, update: (next: Partial<Preferences>) => setPreferences((current) => ({ ...current, ...next })), reset: () => setPreferences(defaults) }), [preferences, resolvedTheme]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}
export function useThemeSettings() { return useContext(ThemeContext); }
