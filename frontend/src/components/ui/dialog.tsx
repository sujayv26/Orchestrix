import { X } from "lucide-react";
import { Dialog as Primitive } from "radix-ui";
import type { ReactElement, ReactNode } from "react";
import { cn } from "@/lib/utils";
import { Button } from "./controls";

export function Dialog({
  trigger,
  title,
  description,
  placement = "center",
  children,
  open,
  onOpenChange,
}: {
  trigger: ReactElement;
  title: string;
  description: string;
  placement?: "center" | "left" | "right";
  children: ReactNode;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  return (
    <Primitive.Root open={open} onOpenChange={onOpenChange}>
      <Primitive.Trigger asChild>{trigger}</Primitive.Trigger>
      <Primitive.Portal>
        <Primitive.Overlay className="dialog-overlay" />
        <Primitive.Content className={cn("dialog-surface", "dialog-" + placement)}>
          <div className="dialog-heading">
            <div>
              <Primitive.Title className="dialog-title">{title}</Primitive.Title>
              <Primitive.Description className="dialog-description">
                {description}
              </Primitive.Description>
            </div>
            <Primitive.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close dialog">
                <X size={18} aria-hidden="true" />
              </Button>
            </Primitive.Close>
          </div>
          {children}
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}

export function CloseDialog({ children }: { children: ReactElement }) {
  return <Primitive.Close asChild>{children}</Primitive.Close>;
}
