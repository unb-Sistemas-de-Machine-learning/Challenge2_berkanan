import { useState, type FormEvent } from "react"
import { ArrowLeft, ChevronDown } from "lucide-react"
import { Link, useOutletContext } from "react-router-dom"
import { AnalysisResult } from "@/components/analysis/AnalysisResult"
import {
  CamposNutricionais,
  EMPTY_NUTRITION_INPUT,
  serializeNutritionInput,
} from "@/components/analysis/CamposNutricionais"
import { ErrorState } from "@/components/ui/ErrorState"
import { LoadingState } from "@/components/ui/LoadingState"
import type { AppShellOutletContext } from "@/components/layout/AppShell"
import { api, ApiError } from "@/lib/api-client"
import type { AnalysisResponse, CategoriaProduto, ConfirmedData, TipoAlimento } from "@/types/analysis"

const CATEGORY_OPTIONS: { value: CategoriaProduto; label: string }[] = [
  { value: "outro", label: "Outro" },
  { value: "queijo", label: "Queijo" },
  { value: "leite", label: "Leite" },
  { value: "leite_fermentado", label: "Iogurte ou leite fermentado" },
  { value: "ovos", label: "Ovos" },
  { value: "carne_peixe", label: "Carne ou peixe" },
  { value: "frutas_vegetais_cereais_castanhas", label: "Fruta, verdura, legume, cereal ou castanha" },
  { value: "farinha", label: "Farinha" },
  { value: "oleo_azeite", label: "Óleo ou azeite" },
  { value: "sal", label: "Sal" },
]

export default function Rotulo() {
  const { userProfile } = useOutletContext<AppShellOutletContext>()
  const [tipoAlimento, setTipoAlimento] = useState<TipoAlimento | "">("")
  const [categoriaProduto, setCategoriaProduto] = useState<CategoriaProduto>("outro")
  const [productName, setProductName] = useState("")
  const [values, setValues] = useState({ ...EMPTY_NUTRITION_INPUT })
  const [allergens, setAllergens] = useState("")
  const [possibleAllergens, setPossibleAllergens] = useState("")
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  const updateValue = (key: keyof typeof values, value: string) => {
    setValues((current) => ({ ...current, [key]: value }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!tipoAlimento) return

    const nutritionValues = serializeNutritionInput(values)
    const confirmedData: ConfirmedData = {
      tipo_alimento: tipoAlimento,
      categoria_produto: categoriaProduto,
      ...(productName.trim() ? { product_name: productName.trim() } : {}),
      ...(Object.keys(nutritionValues).length > 0 ? { values_per_100g: nutritionValues } : {}),
      ...(allergens.trim() ? { alergicos_contem: allergens.trim() } : {}),
      ...(possibleAllergens.trim() ? { alergicos_pode_conter: possibleAllergens.trim() } : {}),
    }

    setError("")
    setAnalysis(null)
    setLoading(true)
    try {
      const response = await api.analyze({
        request_type: "ocr_analysis",
        confirmed_data: confirmedData,
        ...(userProfile.has_diabetes || userProfile.has_hypertension ? { user_profile: userProfile } : {}),
      })
      setAnalysis(response)
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Não foi possível concluir a análise.")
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
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Confirmar dados do rótulo</h1>
        <p className="text-sm leading-6 text-[var(--muted)]">
          Preencha os valores que aparecem na embalagem. Nada será analisado antes desta confirmação.
        </p>
      </section>

      <form onSubmit={submit} className="grid w-full min-w-0 max-w-full grid-cols-1 gap-6 rounded-2xl border border-border bg-surface p-4 shadow-[var(--shadow)] sm:p-6">
        <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
          Tipo de alimento <span className="text-[var(--fake)]" aria-hidden="true">*</span>
          <span className="relative block w-full min-w-0 max-w-full">
            <select
              required
              value={tipoAlimento}
              onChange={(event) => setTipoAlimento(event.target.value as TipoAlimento | "")}
              className="min-h-12 w-full min-w-0 max-w-full appearance-none rounded-xl border border-border bg-surface px-3 pr-10 text-base text-foreground"
            >
              <option value="">Selecione sólido ou líquido</option>
              <option value="solido">Sólido</option>
              <option value="liquido">Líquido</option>
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground" size={18} aria-hidden="true" />
          </span>
        </label>

        <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
          Categoria do produto
          <span className="relative block w-full min-w-0 max-w-full">
            <select
              value={categoriaProduto}
              onChange={(event) => setCategoriaProduto(event.target.value as CategoriaProduto)}
              className="min-h-12 w-full min-w-0 max-w-full appearance-none rounded-xl border border-border bg-surface px-3 pr-10 text-base text-foreground"
            >
              {CATEGORY_OPTIONS.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground" size={18} aria-hidden="true" />
          </span>
        </label>

        <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
          Nome do produto (opcional)
          <input
            value={productName}
            onChange={(event) => setProductName(event.target.value)}
            autoComplete="off"
            className="min-h-12 w-full min-w-0 max-w-full rounded-xl border border-border bg-surface px-3 text-base text-foreground"
          />
        </label>

        <CamposNutricionais
          idPrefix="rotulo"
          unitBasis={tipoAlimento === "liquido" ? "100 ml" : "100 g"}
          values={values}
          onChange={updateValue}
        />

        <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
          ALÉRGICOS: contém (opcional)
          <textarea
            rows={2}
            value={allergens}
            onChange={(event) => setAllergens(event.target.value)}
            className="min-h-20 w-full min-w-0 max-w-full resize-y rounded-xl border border-border bg-surface p-3 text-base text-foreground"
          />
        </label>
        <label className="grid w-full min-w-0 max-w-full gap-2 text-sm font-medium">
          ALÉRGICOS: pode conter (opcional)
          <textarea
            rows={2}
            value={possibleAllergens}
            onChange={(event) => setPossibleAllergens(event.target.value)}
            className="min-h-20 w-full min-w-0 max-w-full resize-y rounded-xl border border-border bg-surface p-3 text-base text-foreground"
          />
        </label>

        {error ? <ErrorState message={error} /> : null}
        {loading ? <LoadingState message="Enviando os dados confirmados..." /> : null}
        <button
          type="submit"
          disabled={!tipoAlimento || loading}
          className="min-h-12 w-full rounded-xl bg-primary px-5 font-semibold text-primary-foreground disabled:cursor-not-allowed disabled:border disabled:border-border disabled:bg-surface-muted disabled:text-muted-foreground sm:w-auto"
        >
          {loading ? "Analisando…" : "Confirmar e analisar"}
        </button>
      </form>

      {analysis ? <AnalysisResult analysis={analysis} /> : null}
    </div>
  )
}
