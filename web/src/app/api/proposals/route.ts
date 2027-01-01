import { z } from 'zod'
import { ACTION_IDS, ACTIONS } from '@/lib/actions'
import { getDb } from '@/server/db/client'
import { json, sameOrigin, visitor } from '@/server/http'
import { ActionError, createProposal } from '@/server/services/approvals'
import { caseIdSchema, getItem } from '@/server/services/items'
import { take } from '@/server/services/limits'

const body = z.object({ caseId: caseIdSchema, action: z.enum(ACTION_IDS) })

/** A person proposes an action themselves. The proof is the item's own evidence. */
export async function POST(request: Request) {
  if (!sameOrigin(request)) return json({ error: 'Not allowed.' }, 403)
  const input = body.safeParse(await request.json().catch(() => null))
  if (!input.success) return json({ error: 'Not a valid proposal.' }, 400)
  const { id, setCookie } = visitor(request)
  const db = await getDb()
  const detail = await getItem(db, input.data.caseId)
  if (!detail) return json({ error: 'No such PO item.' }, 404)
  if (!(await take(db, `propose:${new Date().toISOString().slice(0, 13)}`, id, 60)))
    return json({ error: 'Too many proposals. Try again later.' }, 429, setCookie)
  try {
    const proposal = await createProposal(db, {
      visitorId: id,
      caseId: input.data.caseId,
      action: input.data.action,
      rationale: ACTIONS[input.data.action].detail,
      eventIds: detail.events.filter((e) => e.proves.length > 0).map((e) => e.eventId),
      source: 'person',
    })
    return json({ proposal }, 200, setCookie)
  } catch (error) {
    if (error instanceof ActionError) return json({ error: error.message }, error.status, setCookie)
    throw error
  }
}
