import type { AnalysisRequest, AnalysisResponse } from "@/types/analysis"

const ANALYZE_TIMEOUT_MS = 60_000

export type ApiErrorCode = "configuration" | "network" | "timeout" | "http" | "invalid"

export class ApiError extends Error {
  readonly code: ApiErrorCode
  readonly status?: number

  constructor(message: string, code: ApiErrorCode, status?: number) {
    super(message)
    this.name = "ApiError"
    this.code = code
    this.status = status
  }
}

function getApiBaseUrl(): string {
  const configuredUrl = import.meta.env.VITE_API_BASE_URL?.trim()
  if (configuredUrl) return configuredUrl.replace(/\/+$/, "")
  if (import.meta.env.DEV) return "http://127.0.0.1:8000"

  throw new ApiError(
    "A URL da API não está configurada. Defina VITE_API_BASE_URL para produção.",
    "configuration",
  )
}

async function analyze(payload: AnalysisRequest): Promise<AnalysisResponse> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), ANALYZE_TIMEOUT_MS)

  try {
    let response: Response
    try {
      response = await fetch(`${getApiBaseUrl()}/api/analyze`, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
        signal: controller.signal,
      })
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        throw new ApiError("A análise demorou demais. Tente novamente.", "timeout")
      }
      if (error instanceof ApiError) throw error
      throw new ApiError(
        "Não foi possível conectar à API. Verifique a conexão e tente novamente.",
        "network",
      )
    }

    if (!response.ok) {
      throw new ApiError(`A API retornou um erro (HTTP ${response.status}). Tente novamente.`, "http", response.status)
    }

    try {
      return (await response.json()) as AnalysisResponse
    } catch {
      throw new ApiError("A API retornou uma resposta inválida.", "invalid")
    }
  } finally {
    clearTimeout(timeout)
  }
}

export const api = { analyze }
