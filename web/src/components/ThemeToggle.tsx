'use client'

export function ThemeToggle() {
  return (
    <button
      type="button"
      className="btn text-sm"
      onClick={() => {
        const dark = document.documentElement.classList.toggle('dark')
        try {
          localStorage.setItem('theme', dark ? 'dark' : 'light')
        } catch {}
      }}
    >
      <span className="dark:hidden">Dark</span>
      <span className="hidden dark:inline">Light</span>
      <span className="sr-only">colours</span>
    </button>
  )
}
