'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'

const LINKS = [
  ['/', 'Start'],
  ['/queue', 'Work queue'],
  ['/overview', 'Overview'],
] as const

export function Nav() {
  const path = usePathname()
  return (
    <nav aria-label="Main">
      <ul className="flex flex-wrap gap-1 text-sm font-semibold">
        {LINKS.map(([href, label]) => (
          <li key={href}>
            <Link
              href={href}
              aria-current={path === href ? 'page' : undefined}
              className="inline-flex min-h-11 items-center rounded-xl px-3 hover:bg-row aria-[current=page]:bg-marker aria-[current=page]:text-[#1c1812]"
            >
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
