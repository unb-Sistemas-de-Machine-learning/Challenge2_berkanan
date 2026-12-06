import type { RecommendationTone } from "@/types/analysis"
import { clamp } from "@/lib/utils"

type ClassificationPresentation = {
  key: RecommendationTone
  label: string
  tone: RecommendationTone
  hint: string
}

const PRESENTATIONS: Record<RecommendationTone, Omit<ClassificationPresentation, "key" | "tone">> = {
  SAUDAVEL: { label: "Saudável", hint: "Os valores informados estão alinhados aos critérios analisados." },
  ATENCAO: { label: "Atenção", hint: "Este produto merece atenção aos valores nutricionais e avisos." },
  EVITAR: { label: "Evitar", hint: "A análise encontrou pontos que recomendam evitar este produto." },
  INCONCLUSIVO: { label: "Inconclusivo", hint: "Não há evidência suficiente para uma recomendação precisa." },
  ERRO: { label: "Erro na análise", hint: "Não foi possível concluir a análise deste rótulo." },
}

export function getClassificationPresentation(classification?: string | null): ClassificationPresentation {
  const key = String(classification || "INCONCLUSIVO").trim().toUpperCase() as RecommendationTone
  const safeKey = key in PRESENTATIONS ? key : "INCONCLUSIVO"
  return { key: safeKey, tone: safeKey, ...PRESENTATIONS[safeKey] }
}

export function formatConfidence(score?: number | null): string {
  if (typeof score !== "number" || !Number.isFinite(score)) return "—"
  return `${Math.round(clamp(score, 0, 1) * 100)}%`
}

export function confidencePercent(score?: number | null): number {
  if (typeof score !== "number" || !Number.isFinite(score)) return 0
  return Math.round(clamp(score, 0, 1) * 100)
}
