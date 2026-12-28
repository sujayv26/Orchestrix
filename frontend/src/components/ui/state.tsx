import { AlertCircle, CheckCircle2, Circle, Clock3, ShieldAlert } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { OrchestrixLogo } from "../OrchestrixLogo";
import { cn } from "@/lib/utils";

const indicators = {
  neutral: Circle,
  active: CheckCircle2,
  pending: Clock3,
  attention: ShieldAlert,
  error: AlertCircle,
} satisfies Record<string, LucideIcon>;

export type StatusTone = keyof typeof indicators;

export function Status({ tone = "neutral", children }: { tone?: StatusTone; children: ReactNode }) {
  const Icon = indicators[tone];
  return (
    <span className={cn("status-indicator", "status-" + tone)}>
      <Icon size={14} aria-hidden="true" />
      {children}
    </span>
  );
}

export function ActionFeedback({ error, success }: { error?: string; success?: string }) {
  return (
    <>
      {error && (
        <p className="form-feedback form-error" role="alert">
          {error}
        </p>
      )}
      {success && (
        <p className="form-feedback form-success" role="status">
          {success}
        </p>
      )}
    </>
  );
}

export function StateCard({
  title,
  description,
  icon: Icon,
  tone = "neutral",
  children,
}: {
  title: string;
  description: string;
  icon: LucideIcon;
  tone?: "neutral" | "error";
  children?: ReactNode;
}) {
  return (
    <section
      className={cn("state-card", "state-" + tone)}
      role={tone === "error" ? "alert" : undefined}
    >
      <span className="state-icon">
        <Icon size={22} strokeWidth={1.7} aria-hidden="true" />
      </span>
      <div className="state-copy">
        <h2>{title}</h2>
        <p>{description}</p>
        {children && <div className="state-actions">{children}</div>}
      </div>
    </section>
  );
}

export function LoadingState({ label }: { label: string }) {
  return (
    <div className="state-card state-loading" role="status" aria-busy="true">
      <span aria-hidden="true">
        <OrchestrixLogo size={32} motion="loading" variant="icon" />
      </span>
      <div className="state-copy">
        <p>{label}</p>
        <span className="skeleton skeleton-line" aria-hidden="true" />
        <span className="skeleton skeleton-line skeleton-short" aria-hidden="true" />
      </div>
    </div>
  );
}
