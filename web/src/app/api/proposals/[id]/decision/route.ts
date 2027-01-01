import { z } from 'zod'
import { getDb } from '@/server/db/client'
import { json, sameOrigin, visitor } from '@/server/http'
import { ActionError, decide, decisionSchema } from '@/server/services/approvals'

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  if (!sameOrigin(request)) return json({ error: 'Not allowed.' }, 403)
  const proposalId = z.coerce.number().int().positive().max(2_147_483_647).safeParse((await params).id)
  const input = decisionSchema.safeParse(await request.json().catch(() => null))
  if (!proposalId.success || !input.success) return json({ error: 'Not a valid decision.' }, 400)
  const { id } = visitor(request)
  try {
    const result = await decide(await getDb(), {
      visitorId: id,
      proposalId: proposalId.data,
      ...input.data,
    })
    return json(result)
  } catch (error) {
    if (error instanceof ActionError) return json({ error: error.message }, error.status)
    throw error
  }
}
