import { useState, type Dispatch, type FormEvent, type SetStateAction } from "react"
import { ArrowLeft, ChevronDown } from "lucide-react"
import { Link, useOutletContext } from "react-router-dom"
import { AnalysisResult } from "@/components/analysis/AnalysisResult"
import {
  CamposNutricionais,
  EMPTY_NUTRITION_INPUT,
  NUTRIENT_FIELDS,
  serializeNutritionInput,
  type NutritionInput,
} from "@/components/analysis/CamposNutricionais"
import { ErrorState } from "@/components/ui/ErrorState"
import { LoadingState } from "@/components/ui/LoadingState"
import type { AppShellOutletContext } from "@/components/layout/AppShell"
import { api, ApiError } from "@/lib/api-client"
import type {
  AnalysisResponse,
  ComparisonBasis,
  ComparisonNutrient,
  ComparisonProduct,
  NutrientKey,
} from "@/types/analysis"

function toComparisonNutrients(values: NutritionInput): Partial<Record<NutrientKey, ComparisonNutrient>> {
  const numericValues = serializeNutritionInput(values)
  const nutrients: Partial<Record<NutrientKey, ComparisonNutrient>> = {}
  for (const { key } of NUTRIENT_FIELDS) {
    const value = numericValues[key]
    if (value === undefined) continue
    const unit = key === "valor_energetico_kcal" ? "kcal" : key === "sodio_mg" ? "mg" : "g"
    nutrients[key] = { value, unit }
  }
  return nutrients
}

export default function Comparar() {
  const { userProfile } = useOutletContext<AppShellOutletContext>()
  const [basis, setBasis] = useState<ComparisonBasis>("100g")
  const [nameA, setNameA] = useState("")
  const [nameB, setNameB] = useState("")
  const [valuesA, setValuesA] = useState<NutritionInput>({ ...EMPTY_NUTRITION_INPUT })
  const [valuesB, setValuesB] = useState<NutritionInput>({ ...EMPTY_NUTRITION_INPUT })
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  const updateValues = (
    setter: Dispatch<SetStateAction<NutritionInput>>,
    key: NutrientKey,
    value: string,
  ) => setter((current) => ({ ...current, [key]: value }))

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nutrientsA = toComparisonNutrients(valuesA)
    const nutrientsB = toComparisonNutrients(valuesB)
    if (!nameA.trim() || !nameB.trim() || Object.keys(nutrientsA).length === 0 || Object.keys(nutrientsB).length === 0) {
      setError("Informe o nome e ao menos um valor nutricional para cada produto.")
      return
    }

    const products: ComparisonProduct[] = [
      {
        product_name: nameA.trim(),
        source: "Rótulo informado pelo usuário",
        validated: true,
        nutrients: nutrientsA,
      },
      {
        product_name: nameB.trim(),
        source: "Rótulo informado pelo usuário",
        validated: true,
        nutrients: nutrientsB,
      },
    ]

    setError("")
    setAnalysis(null)
    setLoading(true)
    try {
      const response = await api.analyze({
        request_type: "comparison",
        comparison_data: { basis, products },
        ...(userProfile.has_diabetes || userProfile.has_hypertension ? { user_profile: userProfile } : {}),
      })
      setAnalysis(response)
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Não foi possível comparar os produtos.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="grid w-full min-w-0 max-w-full grid-cols-1 gap-6">
      <Link to="/" className="inline-flex min-h-11 w-fit items-center gap-2 text-sm font-semibold text-[var(--accent)]">
        <ArrowLeft size={18} aria-hidden="true" /> Início
      </Link>
      <section className="grid min-w-0 gap-2">
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Comparar dois produtos</h1>
        <p className="text-sm leading-6 text-[var(--muted)]">
          A comparação descreve diferenças nos dados informados; não escolhe um vencedor.
        </p>
      </section>

      <form onSubmit={submit} className="grid w-full min-w-0 max-w-full gap-5">
        <label className="grid w-full min-w-0 max-w-full gap-2 rounded-2xl border border-border bg-surface p-4 text-sm font-medium shadow-[var(--shadow)]">
          Base comum
          <span className="relative block w-full min-w-0">
            <select
              value={basis}
              onChange={(event) => setBasis(event.target.value as ComparisonBasis)}
              className="min-h-12 w-full min-w-0 max-w-full appearance-none rounded-xl border border-border bg-surface px-3 pr-10 text-base text-foreground"
            >
              <option value="100g">100 g</option>
              <option value="100ml">100 ml</option>
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground" size={18} aria-hidden="true" />
          </span>
        </label>

        <section className="grid w-full min-w-0 max-w-full gap-5 rounded-2xl border border-border bg-surface p-4 shadow-[var(--shadow)] sm:p-6">
          <h2 className="text-lg font-semibold">Produto A</h2>
          <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
            Nome do produto
            <input
              required
              value={nameA}
              onChange={(event) => setNameA(event.target.value)}
              className="min-h-12 w-full min-w-0 max-w-full rounded-xl border border-border bg-surface px-3 text-base text-foreground"
            />
          </label>
          <CamposNutricionais
            idPrefix="produto-a"
            unitBasis={basis === "100g" ? "100 g" : "100 ml"}
            values={valuesA}
            onChange={(key, value) => updateValues(setValuesA, key, value)}
          />
        </section>

        <section className="grid w-full min-w-0 max-w-full gap-5 rounded-2xl border border-border bg-surface p-4 shadow-[var(--shadow)] sm:p-6">
          <h2 className="text-lg font-semibold">Produto B</h2>
          <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
            Nome do produto
            <input
              required
              value={nameB}
              onChange={(event) => setNameB(event.target.value)}
              className="min-h-12 w-full min-w-0 max-w-full rounded-xl border border-border bg-surface px-3 text-base text-foreground"
            />
          </label>
          <CamposNutricionais
            idPrefix="produto-b"
            unitBasis={basis === "100g" ? "100 g" : "100 ml"}
            values={valuesB}
            onChange={(key, value) => updateValues(setValuesB, key, value)}
          />
        </section>

        {error ? <ErrorState message={error} /> : null}
        {loading ? <LoadingState message="Comparando os dados informados..." /> : null}
        <button
          type="submit"
          disabled={loading}
          className="min-h-12 w-full rounded-xl bg-primary px-5 font-semibold text-primary-foreground disabled:cursor-not-allowed disabled:border disabled:border-border disabled:bg-surface-muted disabled:text-muted-foreground sm:w-auto"
        >
          {loading ? "Comparando…" : "Comparar"}
        </button>
      </form>

      {analysis ? <AnalysisResult analysis={analysis} /> : null}
    </div>
  )
}
