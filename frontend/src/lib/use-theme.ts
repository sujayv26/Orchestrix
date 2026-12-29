import { useLayoutEffect, useState } from "react";
const storageKey = "orchestrix.appearance";
type Theme = "paper" | "graphite";

function storedTheme(): Theme {
  try {
    return localStorage.getItem(storageKey) === "graphite" ? "graphite" : "paper";
  } catch {
    return "paper";
  }
}

export function useTheme() {
  const [theme, setTheme] = useState(storedTheme);

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  return {
    theme,
    setTheme(next: Theme) {
      setTheme(next);
      try {
        localStorage.setItem(storageKey, next);
      } catch {
        /* Appearance still applies to this session. */
      }
    },
  };
}
