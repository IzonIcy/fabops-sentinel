import type { LucideIcon } from "lucide-react"
import type { ReactNode } from "react"
import { cn } from "@/lib/utils"

type Surface = "glass" | "card" | "page"
type Tone = "muted" | "danger" | "success" | "primary"

const surfaces: Record<Surface, string> = {
  glass: "glass-card rounded-2xl p-16",
  card: "rounded-2xl border border-[var(--color-card-border)] bg-[var(--color-card)] p-16 shadow-sm",
  page: "min-h-[60vh] gap-4",
}

const tones: Record<Tone, string> = {
  muted: "bg-[var(--color-muted)] text-[var(--color-muted-foreground)]/40",
  danger: "bg-[var(--color-destructive-muted)] text-[var(--color-destructive)]",
  success: "bg-[var(--color-muted)] text-[var(--color-success)]",
  primary: "bg-primary/10 text-primary",
}

interface StatePanelProps {
  icon: LucideIcon
  title: string
  tone?: Tone
  surface?: Surface
  size?: "md" | "lg"
  action?: ReactNode
  children?: ReactNode
  className?: string
}

export function StatePanel({
  icon: Icon,
  title,
  tone = "muted",
  surface = "glass",
  size = "md",
  action,
  children,
  className,
}: StatePanelProps) {
  const large = size === "lg"
  const heading =
    large || surface === "page"
      ? "text-xl"
      : "mt-5 text-lg font-medium"

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center",
        surfaces[surface],
        className,
      )}
    >
      <div
        className={cn(
          "flex items-center justify-center rounded-2xl",
          large ? "mb-5 size-20" : "size-16",
          tones[tone],
        )}
      >
        <Icon className={large ? "size-10" : "size-8"} />
      </div>
      <h2 className={cn("font-semibold text-[var(--color-foreground)]", heading)}>
        {title}
      </h2>
      {children}
      {action}
    </div>
  )
}
