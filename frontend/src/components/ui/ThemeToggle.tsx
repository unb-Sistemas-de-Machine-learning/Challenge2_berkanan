import { useEffect, useState } from "react"
import { Monitor, Moon, Sun } from "lucide-react"

type ThemePreference = "system" | "light" | "dark"

const OPTIONS: { value: ThemePreference; label: string; Icon: typeof Monitor }[] = [
  { value: "system", label: "Sistema", Icon: Monitor },
  { value: "light", label: "Claro", Icon: Sun },
  { value: "dark", label: "Escuro", Icon: Moon },
]

function prefersDarkMode(): boolean {
  return typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: dark)").matches
}

export function ThemeToggle() {
  const [preference, setPreference] = useState<ThemePreference>("system")
  const [systemPrefersDark, setSystemPrefersDark] = useState(prefersDarkMode)

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)")
    const updateSystemPreference = (event: MediaQueryListEvent) => setSystemPrefersDark(event.matches)

    setSystemPrefersDark(media.matches)
    media.addEventListener("change", updateSystemPreference)
    return () => media.removeEventListener("change", updateSystemPreference)
  }, [])

  useEffect(() => {
    const darkMode = preference === "dark" || (preference === "system" && systemPrefersDark)
    document.documentElement.classList.toggle("dark", darkMode)
  }, [preference, systemPrefersDark])

  return (
    <div role="group" aria-label="Tema de cores" className="flex max-w-full shrink-0 items-center gap-0.5 rounded-xl border border-[var(--line)] bg-[var(--surface-muted)] p-0.5">
      {OPTIONS.map(({ value, label, Icon }) => {
        const selected = preference === value
        return (
          <button
            key={value}
            type="button"
            aria-label={`Tema ${label}`}
            aria-pressed={selected}
            onClick={() => setPreference(value)}
            className={`inline-flex min-h-11 items-center justify-center gap-1 whitespace-nowrap rounded-lg px-2 text-xs font-medium transition-colors ${
              selected
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-muted-foreground hover:bg-surface hover:text-foreground"
            }`}
          >
            <Icon size={15} aria-hidden="true" />
            <span>{label}</span>
          </button>
        )
      })}
    </div>
  )
}
