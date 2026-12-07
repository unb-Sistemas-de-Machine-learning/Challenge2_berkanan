export type RequestType = "ocr_analysis" | "comparison" | "qa"
export type RecommendationTone = "SAUDAVEL" | "ATENCAO" | "EVITAR" | "INCONCLUSIVO" | "ERRO"
export type TipoAlimento = "solido" | "liquido"
export type CategoriaProduto =
  | "outro"
  | "queijo"
  | "leite"
  | "leite_fermentado"
  | "ovos"
  | "carne_peixe"
  | "frutas_vegetais_cereais_castanhas"
  | "farinha"
  | "oleo_azeite"
  | "sal"
export type ComparisonBasis = "100g" | "100ml"

export type UserProfile = {
  has_diabetes: boolean
  has_hypertension: boolean
}

export type NutrientKey =
  | "valor_energetico_kcal"
  | "carboidratos_g"
  | "acucares_totais_g"
  | "acucares_adicionados_g"
  | "proteinas_g"
  | "gorduras_totais_g"
  | "gorduras_saturadas_g"
  | "gorduras_trans_g"
  | "fibra_alimentar_g"
  | "sodio_mg"

export type NutrientValues = Partial<Record<NutrientKey, number>>

export type ConfirmedData = {
  tipo_alimento: TipoAlimento
  categoria_produto?: CategoriaProduto
  product_name?: string
  values_per_100g?: NutrientValues
  alergicos_contem?: string
  alergicos_pode_conter?: string
}

export type ComparisonNutrient = {
  value: number
  unit: "kcal" | "g" | "mg"
}

export type ComparisonProduct = {
  product_name: string
  source: string
  validated: true
  nutrients: Partial<Record<NutrientKey, ComparisonNutrient>>
}

export type ComparisonData = {
  basis: ComparisonBasis
  products: ComparisonProduct[]
}

export type MatchedSource = {
  text?: string
  source?: string
  source_title?: string
  source_url?: string
  similarity?: number
}

export type AnalysisRequest = {
  request_type: RequestType
  text?: string
  image_base64?: string
  product_ids?: string[]
  user_profile?: UserProfile
  enable_verifier?: boolean
  verifier_mode?: "rules" | "llm"
  modo_execucao?: "rag" | "llm_puro"
  confirmed_data?: ConfirmedData
  comparison_data?: ComparisonData
}

export type AnalysisResponse = {
  classification: RecommendationTone
  llm_explanation?: string | null
  matched_sources: MatchedSource[]
  warnings: string[]
  verification?: unknown
  llm_calls: number
  response_time_ms: number
  extracted_data?: ConfirmedData | null
}
