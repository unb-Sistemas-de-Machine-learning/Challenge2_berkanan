import { useState, type FormEvent } from "react"
import { ArrowLeft } from "lucide-react"
import { Link, useOutletContext } from "react-router-dom"
import { AnalysisResult } from "@/components/analysis/AnalysisResult"
import { ErrorState } from "@/components/ui/ErrorState"
import { LoadingState } from "@/components/ui/LoadingState"
import type { AppShellOutletContext } from "@/components/layout/AppShell"
import { api, ApiError } from "@/lib/api-client"
import type { AnalysisResponse } from "@/types/analysis"

export default function Duvida() {
  const { userProfile } = useOutletContext<AppShellOutletContext>()
  const [text, setText] = useState("")
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const question = text.trim()
    if (!question) return

    setError("")
    setAnalysis(null)
    setLoading(true)
    try {
      const response = await api.analyze({
        request_type: "qa",
        text: question,
        ...(userProfile.has_diabetes || userProfile.has_hypertension ? { user_profile: userProfile } : {}),
      })
      setAnalysis(response)
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "Não foi possível enviar a pergunta.")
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
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Tirar uma dúvida</h1>
        <p className="text-sm leading-6 text-[var(--muted)]">
          Faça uma pergunta sobre alimentação. A resposta pode não ter evidência suficiente nas fontes disponíveis.
        </p>
      </section>
      <form onSubmit={submit} className="grid w-full min-w-0 max-w-full gap-4 rounded-2xl border border-border bg-surface p-4 shadow-[var(--shadow)] sm:p-6">
        <label htmlFor="question" className="text-sm font-semibold">Sua pergunta</label>
        <textarea
          id="question"
          required
          rows={5}
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="min-h-32 w-full min-w-0 max-w-full resize-y rounded-xl border border-border bg-surface p-3 text-base leading-6 text-foreground"
        />
        {error ? <ErrorState message={error} /> : null}
        {loading ? <LoadingState message="Consultando as fontes..." /> : null}
        <button
          type="submit"
          disabled={!text.trim() || loading}
          className="min-h-12 w-full rounded-xl bg-primary px-5 font-semibold text-primary-foreground disabled:cursor-not-allowed disabled:border disabled:border-border disabled:bg-surface-muted disabled:text-muted-foreground sm:w-auto"
        >
          {loading ? "Enviando…" : "Enviar pergunta"}
        </button>
      </form>
      {analysis ? <AnalysisResult analysis={analysis} /> : null}
    </div>
  )
}
