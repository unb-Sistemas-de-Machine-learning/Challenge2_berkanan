import type { MatchedSource } from "@/types/analysis"

function safeSourceUrl(value?: string): string | undefined {
  if (!value) return undefined
  try {
    const url = new URL(value)
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : undefined
  } catch {
    return undefined
  }
}

export function EvidenceCard({ source }: { source: MatchedSource }) {
  const title = source.source_title?.trim() || source.source?.trim() || "Fonte não identificada"
  const url = safeSourceUrl(source.source_url)

  return (
    <article className="min-w-0 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4">
      <h3 className="break-words text-sm font-semibold">
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer" className="text-[var(--accent)] underline underline-offset-2">
            {title}
          </a>
        ) : title}
      </h3>
      {source.text?.trim() ? (
        <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-[var(--muted)]">{source.text}</p>
      ) : null}
    </article>
  )
}
