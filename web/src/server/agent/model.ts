import 'server-only'
import { z } from 'zod'

export type ToolCall = { id: string; type: 'function'; function: { name: string; arguments: string } }
export type ChatMessage =
  | { role: 'system' | 'user'; content: string }
  | { role: 'assistant'; content: string | null; tool_calls?: ToolCall[] }
  | { role: 'tool'; tool_call_id: string; content: string }

export type ChatReply = { content: string | null; toolCalls: ToolCall[] }

/** The one thing the agent needs from a model. Tests pass a scripted one. */
export type ChatModel = {
  name: string
  chat(messages: ChatMessage[], tools: unknown[] | null): Promise<ChatReply>
}

const reply = z.object({
  choices: z
    .array(
      z.object({
        message: z.object({
          content: z.string().nullish(),
          tool_calls: z
            .array(
              z.object({
                id: z.string(),
                type: z.literal('function'),
                function: z.object({ name: z.string(), arguments: z.string() }),
              }),
            )
            .nullish(),
        }),
      }),
    )
    .min(1),
})

export class ModelError extends Error {
  constructor(readonly status: number) {
    super(`The model request failed (${status}).`)
  }
}

/** Groq's OpenAI-compatible API. Null when no key or model is set. */
export function groqModel(
  env: Record<string, string | undefined> = process.env,
  request: typeof fetch = fetch,
): ChatModel | null {
  const key = env.GROQ_API_KEY
  const name = env.GROQ_MODEL
  if (!key || !name) return null
  return {
    name,
    async chat(messages, tools) {
      const response = await request('https://api.groq.com/openai/v1/chat/completions', {
        method: 'POST',
        headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
        body: JSON.stringify({
          model: name,
          messages,
          temperature: 0.1,
          max_completion_tokens: 900,
          ...(tools ? { tools, tool_choice: 'auto' } : {}),
        }),
        signal: AbortSignal.timeout(30_000),
      })
      if (!response.ok) throw new ModelError(response.status)
      const message = reply.parse(await response.json()).choices[0]!.message
      return { content: message.content ?? null, toolCalls: message.tool_calls ?? [] }
    },
  }
}
