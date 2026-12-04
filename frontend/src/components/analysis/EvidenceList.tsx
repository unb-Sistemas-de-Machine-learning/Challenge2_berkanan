import type { MatchedSource } from "@/types/analysis"
import { EvidenceCard } from "@/components/analysis/EvidenceCard"

export function EvidenceList({ sources }: { sources: MatchedSource[] }) {
  if (sources.length === 0) return null

  return (
    <details className="min-w-0 rounded-xl border border-[var(--line)] bg-[var(--surface-2)]">
      <summary className="flex min-h-12 cursor-pointer items-center px-4 font-semibold">
        Ver fontes ({sources.length})
      </summary>
      <div className="grid gap-3 border-t border-[var(--line)] p-4">
        {sources.map((source, index) => (
          <EvidenceCard key={`${source.source ?? "fonte"}-${index}`} source={source} />
        ))}
      </div>
    </details>
  )
}
