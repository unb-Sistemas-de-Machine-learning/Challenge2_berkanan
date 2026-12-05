import { LoaderCircle } from "lucide-react"

type LoadingStateProps = {
  message?: string
}

export function LoadingState({ message = "Analisando sua afirmação..." }: LoadingStateProps) {
  return (
    <div
      className="inline-flex min-h-12 items-center gap-3 rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 py-3"
      role="status"
      aria-live="polite"
    >
      <LoaderCircle className="shrink-0 animate-spin text-[var(--accent)]" size={20} aria-hidden="true" />
      <span className="text-sm text-[var(--muted)]">{message}</span>
    </div>
  )
}