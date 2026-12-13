import type { SeverityLevel } from "@/types"

export const severityBorderColor: Record<SeverityLevel, string> = {
  high: "border-l-[var(--color-destructive)]",
  medium: "border-l-[var(--color-warning)]",
  low: "border-l-[var(--color-success)]",
}

export const severityBadgeVariant: Record<SeverityLevel, "danger" | "warning" | "info"> = {
  high: "danger",
  medium: "warning",
  low: "info",
}

export const severityTextColor: Record<SeverityLevel, string> = {
  high: "var(--color-destructive)",
  medium: "var(--color-warning)",
  low: "var(--color-success)",
}

export const statusStyles: Record<string, { dot: string; bg: string; label: string }> = {
  normal: { dot: "var(--color-success)", bg: "var(--color-success-muted)", label: "Normal" },
  warning: { dot: "var(--color-warning)", bg: "var(--color-warning-muted)", label: "Warning" },
  stop: { dot: "var(--color-destructive)", bg: "var(--color-destructive-muted)", label: "Stop" },
  info: { dot: "var(--color-info)", bg: "var(--color-info-muted)", label: "Info" },
}
