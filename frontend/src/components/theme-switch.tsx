import { Moon, Sun } from "lucide-react";
import type { useTheme } from "@/lib/use-theme";
import { Button, Hint } from "@/components/ui/controls";

export function ThemeSwitch({
  theme,
  setTheme,
  showLabel = false,
}: ReturnType<typeof useTheme> & { showLabel?: boolean }) {
  const next = theme === "paper" ? "graphite" : "paper";
  const label = next === "graphite" ? "Switch to dark theme" : "Switch to light theme";
  const Icon = next === "graphite" ? Moon : Sun;

  return (
    <Hint label={label}>
      <Button
        aria-label={label}
        variant="secondary"
        size={showLabel ? undefined : "icon"}
        onClick={() => setTheme(next)}
      >
        {showLabel && label}
        <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
      </Button>
    </Hint>
  );
}
