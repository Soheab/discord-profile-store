import { Button, InlineNotice, Spinner, Stack, Text } from "@discord-mana/components";
import { ArrowSmallLeftIcon, ChevronSmallDownIcon, CloudUploadIcon, FolderIcon, ServerIcon, SettingsIcon, UserCircleIcon } from "@discord-mana/icons";
import { useState, type ComponentType, type ReactNode } from "react";
import { Link, useLocation } from "react-router";

import { errorMessage } from "../api/client.ts";
import type { ProfileChange } from "../api/schema.ts";

export function Page({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="page">
      <header className="page-header">
        <h1 className="page-title">{title}</h1>
        {actions !== undefined && <div className="page-actions">{actions}</div>}
      </header>
      <Stack gap={24}>{children}</Stack>
    </section>
  );
}

export function Section({ title, description, children, collapsible = false }: { title: string; description?: ReactNode; children: ReactNode; collapsible?: boolean }) {
  const { pathname } = useLocation();
  if (collapsible) return (
    <CollapsibleSection key={JSON.stringify([pathname, title])} path={pathname} title={title} description={description}>
      {children}
    </CollapsibleSection>
  );
  return (
    <section className="panel">
      <Stack gap={12}>
        <h2 className="section-title">{title}</h2>
        {description !== undefined && <Text variant="body-sm/normal" color="text-muted">{description}</Text>}
        {children}
      </Stack>
    </section>
  );
}

function CollapsibleSection({ path, title, description, children }: { path: string; title: string; description: ReactNode; children: ReactNode }) {
  const storageKey = `profile-store-section:${JSON.stringify([path, title])}`;
  const [open, setOpen] = useState(() => {
    try { return localStorage.getItem(storageKey) === "open"; } catch { return false; }
  });
  return (
    <details className="panel collapsible-panel" open={open} onToggle={(event) => {
      const expanded = event.currentTarget.open;
      setOpen(expanded);
      try {
        if (expanded) localStorage.setItem(storageKey, "open");
        else localStorage.removeItem(storageKey);
      } catch { /* The section still works without storage. */ }
    }}>
      <summary><h2 className="section-title">{title}</h2><ChevronSmallDownIcon size="sm" aria-hidden="true" /></summary>
      <Stack gap={12}>
        {description !== undefined && <Text variant="body-sm/normal" color="text-muted">{description}</Text>}
        {children}
      </Stack>
    </details>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <output className="loading">
      <Spinner />
      <Text variant="body-sm/normal" color="text-muted">
        {label}
      </Text>
    </output>
  );
}

export function ErrorNotice({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <InlineNotice
      type="critical"
      message={errorMessage(error)}
      {...(onRetry === undefined ? {} : { action: { text: "Try again", onClick: onRetry } })}
    />
  );
}

/** A plain router link styled as a button. */
export function LinkButton({ to, text, variant = "secondary", icon }: { to: string; text: string; variant?: "primary" | "secondary"; icon?: ComponentType<{ size?: "xs"; "aria-hidden"?: boolean }> }) {
  const Icon = icon ?? (text.startsWith("Back") || text.startsWith("All ") ? ArrowSmallLeftIcon : to.includes("import") ? CloudUploadIcon : to.includes("servers") ? ServerIcon : to.includes("account") || to.includes("settings") ? SettingsIcon : to.includes("current") ? UserCircleIcon : to.includes("profiles") ? FolderIcon : undefined);
  return (
    <Link to={to} className={`link-button link-button-${variant}`}>
      {Icon && <Icon size="xs" aria-hidden={true} />}
      {text}
    </Link>
  );
}

export function Changes({ changes }: { changes: ProfileChange[] }) {
  if (changes.length === 0) {
    return <InlineNotice type="info" message="Nothing changed." />;
  }
  return (
    <ul className="changes">
      {changes.map((change) => (
        <li key={`${change.field}:${change.old ?? ""}:${change.new ?? ""}`}>
          <Text variant="body-sm/semibold">{change.field}</Text>
          <Text variant="body-sm/normal" color="text-muted">
            {change.old ?? "None"} → {change.new ?? "None"}
          </Text>
        </li>
      ))}
    </ul>
  );
}

/** Ask before a destructive action, inline, without a browser dialog. */
export function ConfirmButton({
  text,
  confirmText,
  onConfirm,
  loading = false,
}: {
  text: string;
  confirmText: string;
  onConfirm: () => void;
  loading?: boolean;
}) {
  return (
    <details className="confirm">
      <summary className="link-button link-button-critical">{text}</summary>
      <div className="confirm-body">
        <Text variant="body-sm/normal">{confirmText}</Text>
        <Button variant="critical-primary" size="sm" text="Yes, do it" loading={loading} onClick={onConfirm} />
      </div>
    </details>
  );
}

export function formatDate(value: string | null | undefined): string {
  if (value === null || value === undefined) {
    return "Never";
  }
  return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}


export function SourceCodeLink() {
  return <a href="https://github.com/Soheab/discord-profile-store">Source on GitHub</a>;
}
