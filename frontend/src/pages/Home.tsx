import { ArrowRight, HelpCircle, Scale, ScanLine } from "lucide-react"
import { Link, useOutletContext } from "react-router-dom"
import type { AppShellOutletContext } from "@/components/layout/AppShell"

const actions = [
  {
    to: "/rotulo",
    title: "Analisar rótulo",
    description: "Informe os dados nutricionais e confirme antes de enviar.",
    icon: ScanLine,
  },
  {
    to: "/comparar",
    title: "Comparar dois produtos",
    description: "Compare os valores informados na mesma base.",
    icon: Scale,
  },
  {
    to: "/duvida",
    title: "Tirar uma dúvida",
    description: "Envie uma pergunta sobre alimentação.",
    icon: HelpCircle,
  },
] as const

export default function Home() {
  const { userProfile, setUserProfile } = useOutletContext<AppShellOutletContext>()

  return (
    <div className="grid w-full min-w-0 max-w-full grid-cols-1 gap-6">
      <section className="grid gap-2">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--accent)]">Informação alimentar</p>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">O que você quer fazer?</h1>
        <p className="max-w-xl text-sm leading-6 text-[var(--muted)]">
          Use dados confirmados e consulte as fontes apresentadas junto aos resultados.
        </p>
      </section>

      <section aria-labelledby="health-profile-heading" className="grid w-full min-w-0 grid-cols-1 gap-3 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4 shadow-[var(--shadow)]">
        <div>
          <h2 id="health-profile-heading" className="font-semibold">Perfil de saúde (opcional)</h2>
          <p className="mt-1 text-sm leading-5 text-[var(--muted)]">
            Fica somente nesta sessão e é enviado à API no campo de perfil.
          </p>
        </div>
        <label className="flex min-h-11 cursor-pointer items-center justify-between gap-4 rounded-xl px-1 text-sm">
          <span>Tenho diabetes</span>
          <input
            type="checkbox"
            className="h-5 w-5 accent-[var(--accent)]"
            checked={userProfile.has_diabetes}
            onChange={(event) => setUserProfile((current) => ({ ...current, has_diabetes: event.target.checked }))}
          />
        </label>
        <label className="flex min-h-11 cursor-pointer items-center justify-between gap-4 rounded-xl px-1 text-sm">
          <span>Tenho hipertensão</span>
          <input
            type="checkbox"
            className="h-5 w-5 accent-[var(--accent)]"
            checked={userProfile.has_hypertension}
            onChange={(event) => setUserProfile((current) => ({ ...current, has_hypertension: event.target.checked }))}
          />
        </label>
      </section>

      <section aria-label="Escolha uma funcionalidade" className="grid w-full min-w-0 grid-cols-1 gap-3">
        {actions.map(({ to, title, description, icon: Icon }) => (
          <Link
            key={to}
            to={to}
            className="group flex min-h-20 min-w-0 items-center gap-4 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-4 shadow-[var(--shadow)] transition hover:border-[var(--accent)]"
          >
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-soft)] text-[var(--accent)]">
              <Icon size={22} aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-semibold">{title}</span>
              <span className="mt-1 block text-sm leading-5 text-[var(--muted)]">{description}</span>
            </span>
            <ArrowRight className="shrink-0 text-[var(--faint)] group-hover:text-[var(--accent)]" size={20} aria-hidden="true" />
          </Link>
        ))}
        <div className="flex min-h-16 items-center gap-3 rounded-2xl border border-dashed border-[var(--line)] px-4 text-sm text-[var(--faint)]" aria-disabled="true">
          <ScanLine size={20} aria-hidden="true" />
          <span>Foto do rótulo (em breve)</span>
        </div>
      </section>
    </div>
  )
}
