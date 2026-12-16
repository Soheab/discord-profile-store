import { AccessibilityIcon, PaintPaletteIcon, CheckmarkSmallIcon } from "@discord-mana/icons";
import { Button, Text } from "@discord-mana/components";
import { Page } from "../components/ui.tsx";
import { themes, useThemeSettings } from "../theme.tsx";

export function SettingsPage() {
  const { preferences, update, reset } = useThemeSettings();
  return (
    <Page title="Settings">
      <div className="settings-layout">
        <nav className="settings-sidebar" aria-label="Settings sections">
          <span className="settings-label">APP SETTINGS</span>
          <a href="#appearance"><PaintPaletteIcon size="xs" aria-hidden="true" /> Appearance</a>
          <a href="#accessibility"><AccessibilityIcon size="xs" aria-hidden="true" /> Accessibility</a>
        </nav>
        <div className="settings-content">
          <section id="appearance" aria-labelledby="appearance-title">
            <h2 id="appearance-title" className="settings-heading">Appearance</h2>
            <p>Make Profile Store feel like home.</p>
            <fieldset className="theme-picker">
              <legend>THEME</legend>
              <Text variant="body-sm/normal" color="text-muted">Choose a style for this browser. Ash, Dark and Onyx share the light style in light mode.</Text>
              <div className="theme-options">
                {themes.map((option) => (
                  <label key={option.value} className={`theme-option${preferences.theme === option.value ? " selected" : ""}`}>
                    <input type="radio" name="theme" value={option.value} checked={preferences.theme === option.value} onChange={() => update({ theme: option.value })} />
                    <span className={`theme-preview theme-preview-${option.value}`} aria-hidden="true"><span /><span /><span /></span>
                    <span className="theme-option-label"><strong>{option.label}</strong>{preferences.theme === option.value && <CheckmarkSmallIcon size="xs" aria-hidden="true" />}</span>
                    <span className="theme-description">{option.description}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="settings-control">
              <label htmlFor="appearance-mode">Appearance mode</label>
              <p>Choose light or dark, or follow your device automatically.</p>
              <select id="appearance-mode" value={preferences.appearance} onChange={(event) => update({ appearance: event.target.value as typeof preferences.appearance })}>
                <option value="system">Match system</option><option value="light">Light</option><option value="dark">Dark</option>
              </select>
            </div>
            {preferences.theme === "glass" && (
              <div className="settings-control glass-control">
                <label htmlFor="glass-tint">Liquid Glass tint</label>
                <p id="glass-help">Adjust how much of the background shows through navigation and controls.</p>
                <div className="glass-sample" aria-hidden="true"><span>Preview</span></div>
                <input
                  id="glass-tint"
                  type="range"
                  min={0}
                  max={100}
                  value={preferences.glassTint}
                  aria-describedby="glass-help glass-override"
                  aria-valuetext={`${preferences.glassTint}% tint`}
                  onChange={(event) => update({ glassTint: event.currentTarget.valueAsNumber })}
                />
                <div className="glass-scale" aria-hidden="true">
                  <span>Clear</span><strong>{preferences.glassTint}%</strong><span>Fully tinted</span>
                </div>
                <p id="glass-override">Your device’s accessibility settings keep glass opaque.</p>
              </div>
            )}
            <div className="settings-control">
              <label htmlFor="density">Content density</label>
              <p>Adjust spacing in supported controls and panels.</p>
              <select id="density" value={preferences.density} onChange={(event) => update({ density: event.target.value as typeof preferences.density })}>
                <option value="compact">Compact</option><option value="default">Default</option><option value="cozy">Cozy</option>
              </select>
            </div>
          </section>
          <section id="accessibility" className="settings-section" aria-labelledby="accessibility-title">
            <h2 id="accessibility-title" className="settings-heading">Accessibility</h2>
            <p>Adjust the interface to work better for you.</p>
            <div className="settings-control">
              <label htmlFor="text-size">Text size</label>
              <p>Increase text throughout the app. Your browser zoom remains available too.</p>
              <select id="text-size" value={preferences.textSize} onChange={(event) => update({ textSize: event.target.value as typeof preferences.textSize })}>
                <option value="normal">Default</option><option value="large">Large</option><option value="larger">Larger</option>
              </select>
            </div>
            <div className="settings-control">
              <label htmlFor="motion">Reduced motion</label>
              <p>Limit animations, or follow your device setting.</p>
              <select id="motion" value={preferences.motion} onChange={(event) => update({ motion: event.target.value as typeof preferences.motion })}>
                <option value="auto">Follow device</option><option value="reduce">Reduce motion</option>
              </select>
            </div>
          </section>
          <div className="settings-reset"><Button variant="secondary" text="Reset appearance settings" onClick={reset} /></div>
        </div>
      </div>
    </Page>
  );
}
