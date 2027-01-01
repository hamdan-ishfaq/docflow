import { getDb } from '@/server/db/client'

export const dynamic = 'force-dynamic'

/** Answers once the database is loaded. A new server needs a few seconds for that. */
export async function GET() {
  await getDb()
  return Response.json({ ready: true })
}
