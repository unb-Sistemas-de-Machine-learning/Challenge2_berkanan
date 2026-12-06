import { useState, type FormEvent } from "react"
import { ArrowLeft, Camera, ChevronDown } from "lucide-react"
import { Link, useOutletContext } from "react-router-dom"
import { AnalysisResult } from "@/components/analysis/AnalysisResult"
import {
  CamposNutricionais,
  EMPTY_NUTRITION_INPUT,
  NUTRIENT_FIELDS,
  serializeNutritionInput,
} from "@/components/analysis/CamposNutricionais"
import { ErrorState } from "@/components/ui/ErrorState"
import { LoadingState } from "@/components/ui/LoadingState"
import type { AppShellOutletContext } from "@/components/layout/AppShell"
import { api, ApiError } from "@/lib/api-client"
import { compressImage } from "@/lib/image"
import type { AnalysisResponse, CategoriaProduto, ConfirmedData, NutrientKey, TipoAlimento } from "@/types/analysis"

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
  const [ocrWarnings, setOcrWarnings] = useState<string[]>([])
  const [ocrLoading, setOcrLoading] = useState(false)
  const [ocrEmpty, setOcrEmpty] = useState(false)
  const [ocrReadFields, setOcrReadFields] = useState<NutrientKey[]>([])

  const updateValue = (key: keyof typeof values, value: string) => {
    setValues((current) => ({ ...current, [key]: value.replace(",", ".") }))
    setOcrReadFields((current) => current.filter((field) => field !== key))
  }

  async function handlePhoto(file: File) {
    setOcrLoading(true)
    setError("")
    setOcrWarnings([])
    setOcrEmpty(false)

    try {
      const image_base64 = await compressImage(file)
      const response = await api.analyze({
        request_type: "ocr_analysis",
        image_base64,
        ...(userProfile.has_diabetes || userProfile.has_hypertension ? { user_profile: userProfile } : {}),
      })
      const extractedData = response.extracted_data
      const extractedValues = extractedData?.values_per_100g
      const readValues = NUTRIENT_FIELDS.reduce<Partial<Record<NutrientKey, number>>>((result, { key }) => {
        const value = extractedValues?.[key]
        if (typeof value === "number" && Number.isFinite(value)) result[key] = value
        return result
      }, {})
      const readFields = NUTRIENT_FIELDS
        .filter(({ key }) => readValues[key] !== undefined)
        .map(({ key }) => key)

      setValues((current) => {
        const nextValues = { ...current }
        for (const key of readFields) {
          const value = readValues[key]
          if (typeof value === "number") nextValues[key] = String(value)
        }
        return nextValues
      })
      if (readFields.length > 0) {
        setOcrReadFields((current) => [...new Set([...current, ...readFields])])
      }
      setOcrEmpty(readFields.length === 0)

      const extractedProductName = extractedData?.product_name
      if (extractedProductName) {
        setProductName((current) => current.trim() ? current : extractedProductName)
      }
      const extractedAllergens = extractedData?.alergicos_contem
      if (extractedAllergens) {
        setAllergens((current) => current.trim() ? current : extractedAllergens)
      }
      const extractedPossibleAllergens = extractedData?.alergicos_pode_conter
      if (extractedPossibleAllergens) {
        setPossibleAllergens((current) => current.trim() ? current : extractedPossibleAllergens)
      }

      const warnings = (response as AnalysisResponse & { warnings?: string[] }).warnings
      setOcrWarnings(warnings ?? [])
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Não foi possível ler a imagem.")
    } finally {
      setOcrLoading(false)
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!tipoAlimento) return

    setOcrReadFields([])
    setOcrEmpty(false)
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

        <label className="flex min-h-12 w-full cursor-pointer items-center justify-center gap-2 rounded-xl border border-border bg-surface px-4 text-sm font-semibold focus-within:ring-2 focus-within:ring-[var(--focus-ring)]">
          <Camera size={18} aria-hidden="true" /> Tirar foto ou escolher imagem
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="sr-only"
            disabled={ocrLoading || loading}
            onChange={(event) => {
              const file = event.target.files?.[0]
              event.target.value = ""
              if (file) void handlePhoto(file)
            }}
          />
        </label>
        {ocrWarnings.length > 0 ? (
          <div role="status" className="grid gap-2 rounded-xl border border-border bg-surface-muted p-4 text-sm">
            <p>Leitura da foto: confira os valores antes de confirmar.</p>
            <ul className="list-inside list-disc">
              {ocrWarnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}
            </ul>
          </div>
        ) : null}
        {ocrLoading ? <LoadingState message="Lendo a foto do rótulo..." /> : null}
        {ocrEmpty && !ocrLoading ? (
          <div role="status" className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--warning)]">
            Não foi possível ler os valores desta foto. Tente outra foto, com a tabela reta e bem iluminada, ou digite os valores abaixo.
          </div>
        ) : null}

        <CamposNutricionais
          idPrefix="rotulo"
          unitBasis={tipoAlimento === "liquido" ? "100 ml" : "100 g"}
          values={values}
          onChange={updateValue}
          acceptDecimalComma
          photoReadFields={ocrReadFields}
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
        {ocrReadFields.length > 0 ? (
          <div role="status" className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4 text-sm text-[var(--warning)]">
            Valores lidos automaticamente da foto: confira cada um com o rótulo antes de confirmar
          </div>
        ) : null}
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
