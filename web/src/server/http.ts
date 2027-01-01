import { createHash, randomUUID } from 'node:crypto'
import { z } from 'zod'

export const VISITOR_COOKIE = 'df_visitor'

/** The visitor's own demo workspace. Not a login: it only keeps approvals apart. */
export function visitor(request: Request): { id: string; setCookie: string | null } {
  const found = request.headers
    .get('cookie')
    ?.match(new RegExp(`(?:^|;\\s*)${VISITOR_COOKIE}=([^;]+)`))?.[1]
  if (found && z.uuid().safeParse(found).success) return { id: found, setCookie: null }
  const id = randomUUID()
  const https =
    (request.headers.get('x-forwarded-proto') ?? new URL(request.url).protocol).startsWith('https')
  return {
    id,
    setCookie: `${VISITOR_COOKIE}=${id}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000${https ? '; Secure' : ''}`,
  }
}

export function addressHash(request: Request): string {
  const address = request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() ?? 'local'
  return createHash('sha256').update(address).digest('hex').slice(0, 24)
}

/** Browsers send Origin on POST. A different site may not write for the visitor. */
export function sameOrigin(request: Request): boolean {
  const origin = request.headers.get('origin')
  if (!origin) return true
  const host = request.headers.get('x-forwarded-host') ?? request.headers.get('host')
  return URL.canParse(origin) && new URL(origin).host === host
}

export function json(body: unknown, status = 200, setCookie?: string | null) {
  const headers = new Headers({ 'content-type': 'application/json', 'cache-control': 'no-store' })
  if (setCookie) headers.set('set-cookie', setCookie)
  return new Response(JSON.stringify(body), { status, headers })
}
