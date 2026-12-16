(function () {
  try {
    var root = document.documentElement;
    var raw = localStorage.getItem("profile-store-preferences");
    var stored = raw ? JSON.parse(raw) : null;
    var value = stored && typeof stored === "object" ? stored : {};
    var oldTheme = localStorage.getItem("profile-store-theme");
    var rawTheme = value.theme || oldTheme;
    var validThemes = ["glass", "light", "dark", "darker", "midnight", "ocean", "forest", "plum"];
    var theme = validThemes.indexOf(rawTheme) !== -1 ? rawTheme : "darker";
    var appearance =
      value.appearance === "system" || value.appearance === "light" || value.appearance === "dark"
        ? value.appearance
        : rawTheme === "system" || rawTheme === "glass"
          ? "system"
          : rawTheme === "light"
            ? "light"
            : "dark";
    var density = value.density === "compact" || value.density === "cozy" ? value.density : "default";
    var motion = value.motion === "reduce" ? "reduce" : "auto";
    var textSize = value.textSize === "large" || value.textSize === "larger" ? value.textSize : "normal";
    var glassTint =
      typeof value.glassTint === "number" && value.glassTint >= 0 && value.glassTint <= 100 ? value.glassTint : 50;

    var systemLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;
    var isLight = appearance === "system" ? systemLight : appearance === "light";
    var resolvedTheme = isLight ? "light" : theme === "dark" || theme === "midnight" ? theme : "darker";

    root.classList.remove("theme-light", "theme-dark", "theme-darker", "theme-midnight");
    root.classList.add("theme-" + resolvedTheme);
    root.dataset.palette = theme;
    root.dataset.density = density;
    root.dataset.motion = motion;
    root.style.colorScheme = resolvedTheme === "light" ? "light" : "dark";
    root.style.setProperty("--glass-opacity", 38 + glassTint * 0.62 + "%");
    if (textSize === "large") root.style.fontSize = "112.5%";
    else if (textSize === "larger") root.style.fontSize = "125%";
  } catch (e) {
    // Fall back to default theme if storage is unavailable.
  }
})();
