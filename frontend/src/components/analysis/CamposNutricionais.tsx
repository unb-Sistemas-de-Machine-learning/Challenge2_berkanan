import type { NutrientKey, NutrientValues } from "@/types/analysis"

export type NutritionInput = Record<NutrientKey, string>

export const NUTRIENT_FIELDS: { key: NutrientKey; label: string }[] = [
  { key: "valor_energetico_kcal", label: "Valor energético (kcal)" },
  { key: "carboidratos_g", label: "Carboidratos (g)" },
  { key: "acucares_totais_g", label: "Açúcares totais (g)" },
  { key: "acucares_adicionados_g", label: "Açúcares adicionados (g)" },
  { key: "proteinas_g", label: "Proteínas (g)" },
  { key: "gorduras_totais_g", label: "Gorduras totais (g)" },
  { key: "gorduras_saturadas_g", label: "Gorduras saturadas (g)" },
  { key: "gorduras_trans_g", label: "Gorduras trans (g)" },
  { key: "fibra_alimentar_g", label: "Fibra alimentar (g)" },
  { key: "sodio_mg", label: "Sódio (mg)" },
]

export const EMPTY_NUTRITION_INPUT: NutritionInput = {
  valor_energetico_kcal: "",
  carboidratos_g: "",
  acucares_totais_g: "",
  acucares_adicionados_g: "",
  proteinas_g: "",
  gorduras_totais_g: "",
  gorduras_saturadas_g: "",
  gorduras_trans_g: "",
  fibra_alimentar_g: "",
  sodio_mg: "",
}

export function serializeNutritionInput(values: NutritionInput): NutrientValues {
  const result: NutrientValues = {}
  for (const { key } of NUTRIENT_FIELDS) {
    const raw = values[key].trim()
    if (!raw) continue
    const value = Number(raw)
    if (Number.isFinite(value) && value >= 0) result[key] = value
  }
  return result
}

type CamposNutricionaisProps = {
  idPrefix: string
  heading?: string
  unitBasis: "100 g" | "100 ml"
  values: NutritionInput
  onChange: (key: NutrientKey, value: string) => void
  acceptDecimalComma?: boolean
  photoReadFields?: NutrientKey[]
}

export function CamposNutricionais({
  idPrefix,
  heading = "Informação nutricional",
  unitBasis,
  values,
  onChange,
  acceptDecimalComma = false,
  photoReadFields = [],
}: CamposNutricionaisProps) {
  return (
    <fieldset className="grid w-full min-w-0 max-w-full grid-cols-1 gap-4">
      <legend className="text-base font-semibold">{heading}</legend>
      <p className="-mt-2 text-sm text-[var(--muted)]">Valores por {unitBasis}. Deixe em branco o que não estiver disponível.</p>
      <div className="grid w-full min-w-0 max-w-full grid-cols-1 gap-3 min-[480px]:grid-cols-2">
        {NUTRIENT_FIELDS.map(({ key, label }) => {
          const id = `${idPrefix}-${key}`
          const wasReadFromPhoto = photoReadFields.includes(key)
          return (
            <label key={key} htmlFor={id} className="grid w-full min-w-0 max-w-full gap-1.5 break-words text-sm font-medium">
              <span className="flex items-center justify-between gap-2">
                {label}
                {wasReadFromPhoto ? (
                  <span className="rounded-full border border-[var(--warning-border)] bg-[var(--warning-bg)] px-2 py-0.5 text-xs font-medium text-[var(--warning)]">
                    Lido da foto
                  </span>
                ) : null}
              </span>
              <input
                id={id}
                name={key}
                type={acceptDecimalComma ? "text" : "number"}
                inputMode="decimal"
                autoComplete="off"
                min={acceptDecimalComma ? undefined : "0"}
                step={acceptDecimalComma ? undefined : "any"}
                value={values[key]}
                onChange={(event) => onChange(key, event.target.value)}
                className={`min-h-12 w-full min-w-0 max-w-full rounded-xl border px-3 text-base ${
                  wasReadFromPhoto
                    ? "border-[var(--warning-border)] bg-[var(--warning-bg)] text-foreground"
                    : "border-border bg-surface text-foreground"
                }`}
              />
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
