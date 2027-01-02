/**
 * Persistent navigation bar — visible on all screens.
 * Includes theme (Blueprint/Forest/High contrast) and mode (Dark/Light) toggles.
 */
import { useState, useEffect } from "react";

const THEMES = ["blueprint", "forest", "contrast"];

export default function NavBar({ screen, onNavigate }) {
  const [theme, setTheme] = useState(() => {
    const stored = localStorage.getItem("ebr-theme");
    return THEMES.includes(stored) ? stored : "blueprint";
  });
  const [mode, setMode] = useState(
    () => localStorage.getItem("ebr-mode") || "dark",
  );

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.setAttribute("data-mode", mode);
    localStorage.setItem("ebr-theme", theme);
    localStorage.setItem("ebr-mode", mode);
  }, [theme, mode]);

  // WAI-ARIA radio group: one Tab stop (the checked radio), arrows move and select, wrapping.
  function onThemeKeyDown(e) {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[
      e.key
    ];
    // Alt, Ctrl or Meta plus an arrow is a browser shortcut (Back, word jump): leave it alone.
    if (!step || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    const radios = e.currentTarget.querySelectorAll('[role="radio"]');
    const current = THEMES.indexOf(theme);
    const next = (current + step + THEMES.length) % THEMES.length;
    setTheme(THEMES[next]);
    radios[next].focus();
  }

  return (
    <nav className="navbar">
      <span className="navbar-brand" onClick={() => onNavigate("home")}>
        <span className="navbar-brand-tile">EB</span>
        <span className="navbar-brand-label">Evil Blunts</span>
      </span>

      <div className="navbar-links">
        <button
          className={`navbar-link ${screen === "home" || screen === "pick" || screen === "table" ? "active" : ""}`}
          onClick={() => onNavigate("home")}
        >
          Home
        </button>
        <button
          className={`navbar-link ${screen === "leaderboard" ? "active" : ""}`}
          onClick={() => onNavigate("leaderboard")}
        >
          Leaderboard
        </button>
      </div>

      <div className="navbar-controls">
        <div
          className="theme-toggle"
          role="radiogroup"
          aria-label="Color theme"
          onKeyDown={onThemeKeyDown}
        >
          <button
            className="theme-btn"
            role="radio"
            aria-label="B, Blueprint theme"
            aria-checked={theme === "blueprint"}
            tabIndex={theme === "blueprint" ? 0 : -1}
            onClick={() => setTheme("blueprint")}
          >
            B
          </button>
          <button
            className="theme-btn"
            role="radio"
            aria-label="F, Forest theme"
            aria-checked={theme === "forest"}
            tabIndex={theme === "forest" ? 0 : -1}
            onClick={() => setTheme("forest")}
          >
            F
          </button>
          <button
            className="theme-btn"
            role="radio"
            aria-label="H, High contrast theme"
            aria-checked={theme === "contrast"}
            tabIndex={theme === "contrast" ? 0 : -1}
            onClick={() => setTheme("contrast")}
          >
            H
          </button>
        </div>

        <button
          className="mode-btn"
          aria-label={
            mode === "dark" ? "Switch to light mode" : "Switch to dark mode"
          }
          aria-pressed={mode === "light"}
          onClick={() => setMode((m) => (m === "dark" ? "light" : "dark"))}
        >
          {mode === "dark" ? "☀️" : "🌙"}
        </button>
      </div>
    </nav>
  );
}
