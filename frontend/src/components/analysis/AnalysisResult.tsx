import { AlertTriangle } from "lucide-react"
import type { AnalysisResponse } from "@/types/analysis"
import { ClassificationBadge } from "@/components/analysis/ClassificationBadge"
import { EvidenceList } from "@/components/analysis/EvidenceList"

const MEDICAL_NOTICE = "O sistema é informativo e não substitui médico, nutricionista ou prescrição."
const ALLERGEN_NOTICE = "Confira sempre a embalagem. Não é possível afirmar que o produto é livre de alergênicos."

export function AnalysisResult({ analysis }: { analysis: AnalysisResponse }) {
  const warnings = [...new Set([...(analysis.warnings ?? []), MEDICAL_NOTICE, ALLERGEN_NOTICE])]
  const explanation = analysis.llm_explanation?.trim()

  return (
    <section aria-labelledby="analysis-result-heading" className="grid w-full min-w-0 max-w-full gap-5 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4 shadow-[var(--shadow)] sm:p-6">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="analysis-result-heading" className="text-lg font-semibold">Resultado</h2>
        <ClassificationBadge classification={analysis.classification} />
      </div>

      <div>
        <h3 className="font-semibold">Explicação</h3>
        <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-[var(--muted)]">
          {explanation || "Não há explicação disponível para esta resposta."}
        </p>
      </div>

      <EvidenceList sources={analysis.matched_sources ?? []} />

      <div className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-[var(--warning)]" role="note">
        <div className="flex items-center gap-2 font-semibold">
          <AlertTriangle size={18} aria-hidden="true" />
          Avisos importantes
        </div>
        <ul className="mt-2 list-disc space-y-1 break-words pl-5 text-sm leading-6">
          {warnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}
        </ul>
      </div>

      <p className="text-right text-xs text-[var(--faint)]">
        Tempo de resposta informado pela API: {(analysis.response_time_ms / 1000).toFixed(1)} s
      </p>
    </section>
  )
}
