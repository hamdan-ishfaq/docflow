import type { Metadata } from 'next'
import Link from 'next/link'
import { Nav } from '@/components/Nav'
import { ThemeToggle } from '@/components/ThemeToggle'
import './globals.css'

export const metadata: Metadata = {
  title: 'DocFlow: what stopped this invoice?',
  description: 'See which purchase invoices had a problem, what happened, and the events that prove it.',
}

// Runs before the first paint, so the page does not flash the wrong colours.
const theme = `try{var t=localStorage.getItem('theme');if(t==='dark'||(!t&&matchMedia('(prefers-color-scheme: dark)').matches))document.documentElement.classList.add('dark')}catch(e){}`

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: theme }} />
      </head>
      <body>
        <svg
          className="wallpaper"
          viewBox="0 0 1600 1000"
          preserveAspectRatio="xMidYMid slice"
          aria-hidden="true"
        >
          <rect className="wall-1" x="-160" y="250" width="620" height="620" rx="120" />
          <rect className="wall-2" x="930" y="-250" width="760" height="760" rx="148" />
          <rect className="wall-3" x="560" y="560" width="560" height="560" rx="108" />
          <rect className="wall-4" x="1230" y="610" width="300" height="300" rx="58" />
        </svg>
        <a href="#main" className="btn btn-main sr-only focus:not-sr-only focus:absolute focus:m-2">
          Skip to content
        </a>
        <div className="mx-auto flex min-h-dvh w-full max-w-6xl flex-col gap-4 p-3 sm:p-6">
          <header className="card flex flex-wrap items-center justify-between gap-2 !py-2">
            <Link href="/" className="inline-flex min-h-11 items-center text-lg font-bold">
              DocFlow
            </Link>
            <div className="order-last w-full sm:order-none sm:w-auto">
              <Nav />
            </div>
            <ThemeToggle />
          </header>
          <main id="main" className="flex flex-1 flex-col gap-4">
            {children}
          </main>
          <footer className="card text-sm text-soft !py-3">
            Public, anonymised purchasing log (BPI Challenge 2019, CC BY 4.0). Amounts are hidden by
            the publisher. No SAP system is connected: every action here is simulated.
          </footer>
        </div>
      </body>
    </html>
  )
}
