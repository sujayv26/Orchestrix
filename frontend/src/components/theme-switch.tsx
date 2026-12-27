import { Moon, Sun } from "lucide-react";
import { useLayoutEffect, useState } from "react";
import { Button, Hint } from "@/components/ui/controls";

const storageKey = "orchestrix.appearance";
type Theme = "paper" | "graphite";

function storedTheme(): Theme {
  try {
    return localStorage.getItem(storageKey) === "graphite" ? "graphite" : "paper";
  } catch {
    return "paper";
  }
}

export function ThemeSwitch() {
  const [theme, setTheme] = useState(storedTheme);

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const next = theme === "paper" ? "graphite" : "paper";
  const label = next === "graphite" ? "Switch to dark theme" : "Switch to light theme";
  const Icon = next === "graphite" ? Moon : Sun;

  return (
    <Hint label={label}>
      <Button
        aria-label={label}
        variant="secondary"
        size="icon"
        onClick={() => {
          setTheme(next);
          try {
            localStorage.setItem(storageKey, next);
          } catch {
            // The in-memory theme still works if storage is disabled.
          }
        }}
      >
        <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
      </Button>
    </Hint>
  );
}
