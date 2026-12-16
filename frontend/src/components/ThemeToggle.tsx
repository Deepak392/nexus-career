import { Moon, Sun } from "lucide-react";
import { useTheme } from "../context/ThemeContext";

export default function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";
  const nextTheme = isDark ? "light" : "dark";

  return (
    <button
      className="theme-toggle"
      type="button"
      onClick={toggleTheme}
      aria-label="Dark mode"
      aria-pressed={isDark}
      title={"Switch to " + nextTheme + " mode"}
    >
      <span
        className="theme-toggle-icon"
        aria-hidden="true"
      >
        {isDark ? <Sun size={18}/> : <Moon size={18}/>}
      </span>

      <span>Dark mode</span>

      <span className="theme-toggle-state">
        {isDark ? "On" : "Off"}
      </span>
    </button>
  );
}