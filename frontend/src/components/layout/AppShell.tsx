import { useState, type Dispatch, type SetStateAction } from "react"
import { Link, NavLink, Outlet } from "react-router-dom"
import { ThemeToggle } from "@/components/ui/ThemeToggle"
import type { UserProfile } from "@/types/analysis"

export type AppShellOutletContext = {
  userProfile: UserProfile
  setUserProfile: Dispatch<SetStateAction<UserProfile>>
}

export function AppShell() {
  const [userProfile, setUserProfile] = useState<UserProfile>({
    has_diabetes: false,
    has_hypertension: false,
  })
  const context: AppShellOutletContext = { userProfile, setUserProfile }
  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-11 min-w-0 items-center justify-center rounded-xl px-2 text-sm font-medium transition-colors focus-visible:outline-none ${
      isActive
        ? "bg-primary text-primary-foreground"
        : "text-muted-foreground hover:bg-surface-muted hover:text-foreground"
    }`

  return (
    <div className="min-h-dvh min-w-0 bg-background text-foreground">
      <header className="border-b border-border bg-surface">
        <div className="mx-auto grid w-full min-w-0 max-w-5xl grid-cols-1 gap-y-3 px-4 py-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center sm:gap-x-5 sm:px-6 md:grid-cols-[auto_minmax(0,1fr)_auto]">
          <Link to="/" className="row-start-1 inline-flex min-h-11 w-fit min-w-0 items-center whitespace-nowrap text-base font-bold tracking-[0.12em] text-primary">
            BERKANAN
          </Link>
          <nav
            aria-label="Navegação principal"
            className="row-start-2 grid min-w-0 grid-cols-3 gap-1 text-sm sm:col-span-2 sm:row-start-2 md:col-span-1 md:col-start-2 md:row-start-1 md:flex md:justify-end"
          >
            <NavLink to="/rotulo" className={navLinkClass}>Rótulo</NavLink>
            <NavLink to="/comparar" className={navLinkClass}>Comparar</NavLink>
            <NavLink to="/duvida" className={navLinkClass}>Dúvida</NavLink>
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl min-w-0 px-4 py-6 sm:px-6 sm:py-8">
        <Outlet context={context} />
      </main>
      <footer className="border-t border-border bg-surface">
        <div className="mx-auto flex w-full max-w-3xl min-w-0 flex-col items-center gap-2 px-4 py-4 sm:px-6">
          <ThemeToggle />
        </div>
      </footer>
    </div>
  )
}