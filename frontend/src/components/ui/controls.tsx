import { cva } from "class-variance-authority";
import { Slot, Tooltip } from "radix-ui";
import type { ComponentProps, ReactElement, Ref } from "react";
import { cn } from "@/lib/utils";

const buttonStyle = cva("button", {
  variants: {
    variant: { primary: "button-primary", secondary: "button-secondary", ghost: "button-ghost" },
    size: { default: "", icon: "button-icon" },
  },
  defaultVariants: { variant: "primary", size: "default" },
});

interface ButtonProps extends ComponentProps<"button"> {
  asChild?: boolean;
  variant?: "primary" | "secondary" | "ghost";
  size?: "default" | "icon";
  ref?: Ref<HTMLButtonElement>;
}

export function Button({
  asChild,
  className,
  type = "button",
  variant,
  size,
  ...props
}: ButtonProps) {
  const styles = cn(buttonStyle({ variant, size }), className);
  if (asChild) return <Slot.Root className={styles} {...props} />;
  return <button className={styles} type={type} {...props} />;
}

export function Input({ className, ...props }: ComponentProps<"input">) {
  return <input className={cn("input", className)} {...props} />;
}

export function Hint({ label, children }: { label: string; children: ReactElement }) {
  return (
    <Tooltip.Provider delayDuration={400}>
      <Tooltip.Root>
        <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content sideOffset={8} className="tooltip">
            {label}
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}
