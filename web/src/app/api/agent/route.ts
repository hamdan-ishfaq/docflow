import { answerQuestion, askSchema, limitsFromEnv } from '@/server/agent/run'
import { groqModel } from '@/server/agent/model'
import type { AgentMessage } from '@/server/agent/types'
import { getDb } from '@/server/db/client'
import { addressHash, json, sameOrigin, visitor } from '@/server/http'
import { take } from '@/server/services/limits'

export const maxDuration = 60

export async function POST(request: Request) {
  if (!sameOrigin(request)) return json({ error: 'Not allowed.' }, 403)
  const input = askSchema.safeParse(await request.json().catch(() => null))
  if (!input.success) return json({ error: 'Write a question of up to 300 characters.' }, 400)
  const { id, setCookie } = visitor(request)
  const address = addressHash(request)
  const db = await getDb()
  const minute = new Date().toISOString().slice(0, 16)
  if (!(await take(db, `ask:${minute}`, address, 30)))
    return json({ error: 'Too many questions. Wait one minute.' }, 429, setCookie)

  const encoder = new TextEncoder()
  const stream = new ReadableStream({
    async start(controller) {
      // One JSON object per line, so each step shows as soon as it happens.
      const emit = (message: AgentMessage) =>
        controller.enqueue(encoder.encode(`${JSON.stringify(message)}\n`))
      try {
        await answerQuestion({
          db,
          model: groqModel(),
          visitorId: id,
          address,
          limits: limitsFromEnv(),
          input: input.data,
          emit,
        })
      } catch (error) {
        console.error('agent:', (error as Error).message)
        emit({ type: 'error', message: 'Something went wrong. Try again.' })
      }
      controller.close()
    },
  })
  const headers = new Headers({
    'content-type': 'application/x-ndjson',
    'cache-control': 'no-store',
  })
  if (setCookie) headers.set('set-cookie', setCookie)
  return new Response(stream, { headers })
}
