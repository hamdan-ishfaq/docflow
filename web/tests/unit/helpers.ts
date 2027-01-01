import { createDb } from '@/server/db/client'
import type { Db } from '@/server/db/types'
import type { ChatModel, ChatReply, ChatMessage } from '@/server/agent/model'

let shared: Promise<Db> | undefined
/** One seeded embedded database per test file. */
export const testDb = () => (shared ??= createDb(''))

export const call = (name: string, args: unknown, id = name): ChatReply => ({
  content: null,
  toolCalls: [{ id, type: 'function', function: { name, arguments: JSON.stringify(args) } }],
})
export const say = (content: string): ChatReply => ({ content, toolCalls: [] })

/** A fake model that plays a fixed script and records what it was sent. */
export function scripted(
  ...script: (ChatReply | ((messages: ChatMessage[]) => ChatReply) | Error)[]
): ChatModel & { requests: { messages: ChatMessage[]; tools: unknown[] | null }[] } {
  const requests: { messages: ChatMessage[]; tools: unknown[] | null }[] = []
  return {
    name: 'scripted',
    requests,
    async chat(messages, tools) {
      requests.push({ messages: structuredClone(messages), tools })
      const next = script[requests.length - 1] ?? script.at(-1)!
      if (next instanceof Error) throw next
      return typeof next === 'function' ? next(messages) : next
    },
  }
}
