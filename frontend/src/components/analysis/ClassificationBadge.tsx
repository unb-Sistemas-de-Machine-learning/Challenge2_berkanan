import { getClassificationPresentation } from "@/lib/classification"
import type { RecommendationTone } from "@/types/analysis"

const BADGE_STYLES: Record<RecommendationTone, string> = {
  SAUDAVEL: "bg-[var(--saudavel-bg)] text-[var(--saudavel)]",
  ATENCAO: "bg-[var(--atencao-bg)] text-[var(--atencao)]",
  EVITAR: "bg-[var(--evitar-bg)] text-[var(--evitar)]",
  INCONCLUSIVO: "bg-[var(--inconclusive-bg)] text-[var(--inconclusive)]",
  ERRO: "bg-[var(--erro-bg)] text-[var(--erro)]",
}

export function ClassificationBadge({ classification }: { classification: RecommendationTone }) {
  const presentation = getClassificationPresentation(classification)

  return (
    <span className={`inline-flex min-h-11 items-center rounded-full px-4 py-2 text-sm font-bold ${BADGE_STYLES[presentation.tone]}`}>
      {presentation.label}
    </span>
  )
}
