import { randomUUID } from 'node:crypto'
import { beforeAll, describe, expect, it } from 'vitest'
import * as s from '@/server/db/schema'
import type { Db } from '@/server/db/types'
import { MAX_STEPS } from '@/server/agent/loop'
import { groqModel, ModelError, type ChatModel } from '@/server/agent/model'
import { answerQuestion, askSchema } from '@/server/agent/run'
import type { AgentMessage, Answer } from '@/server/agent/types'
import { getItem } from '@/server/services/items'
import { getMeta } from '@/server/services/overview'
import { call, say, scripted, testDb } from './helpers'

let db: Db
let caseId: string
let release: number
beforeAll(async () => {
  db = await testDb()
  caseId = (await getMeta(db)).guidedCaseId
  const { events } = (await getItem(db, caseId))!
  release = events.find((e) => e.eventClass === 'block_release')!.eventId
})

async function ask(
  model: ChatModel | null,
  question: string = randomUUID(),
  { daily = 1000, visitorId = randomUUID() as string, queue = false } = {},
) {
  const messages: AgentMessage[] = []
  await answerQuestion({
    db,
    model,
    visitorId,
    address: visitorId,
    limits: { daily, visitor: 100 },
    input: askSchema.parse(queue ? { question, queue: {} } : { question, caseId }),
    emit: (m) => messages.push(m),
  })
  const steps = messages.flatMap((m) => (m.type === 'step' ? [m.step] : []))
  const answer = messages.flatMap((m) => (m.type === 'answer' ? [m.answer] : []))[0] as Answer
  return { steps, answer }
}

const trace = () => call('get_item_trace', { case_id: caseId })

describe('agent loop', () => {
  it('calls tools, streams each step and shows the chosen facts in order', async () => {
    const model = scripted(
      trace(),
      call('propose_action', {
        case_id: caseId,
        action: 'release_block',
        event_ids: [release],
      }),
      say('F6 F2 F999'),
    )
    const { steps, answer } = await ask(model)
    expect(steps.map((x) => [x.tool, x.ok])).toEqual([
      ['get_item_trace', true],
      ['propose_action', true],
    ])
    expect(answer.mode).toBe('model')
    expect(answer.segments.map((x) => x.text.slice(0, 20))).toEqual([
      'The invoice was paid',
      'The goods arrived on',
    ])
    expect(answer.proposals[0]).toMatchObject({ action: 'release_block', decision: null })
    // The tool result went back to the model as a tool message.
    expect(model.requests[1]!.messages.at(-1)).toMatchObject({ role: 'tool' })
  })

  it('never shows a sentence the model wrote', async () => {
    // Both claims came from a real model. The goods came first, and the log has no prices.
    const invented =
      'The invoice was recorded before the goods receipt. [F4] The invoice price differed from the order. [F2]'
    const { answer } = await ask(scripted(trace(), say(invented)))
    const shown = answer.segments.map((x) => x.text).join(' ')
    expect(shown).toContain('The goods receipt came before the invoice.')
    expect(shown).not.toMatch(/recorded before|differed/)
  })

  it('lets rules answer when the model chooses no known fact', async () => {
    const { answer } = await ask(scripted(trace(), say('The price was wrong. F999')))
    expect(answer.mode).toBe('rules')
    expect(answer.note).toContain('chose no fact')
  })

  it('refuses a proposal built on events no tool returned', async () => {
    const { steps, answer } = await ask(
      scripted(
        call('propose_action', {
          case_id: caseId,
          action: 'release_block',
          event_ids: [release],
        }),
        call('vendor_history', { vendor: 'vendor_0124' }),
        say('F1'),
      ),
    )
    expect(steps[0]).toMatchObject({ tool: 'propose_action', ok: false })
    expect(answer.proposals).toEqual([])
  })

  it('only proposes for the item on the screen', async () => {
    const other = '4507000524_00170'
    const { events } = (await getItem(db, other))!
    const id = events.find((e) => e.eventClass === 'block_release')!.eventId
    const { steps } = await ask(
      scripted(
        call('get_item_trace', { case_id: other }),
        call('propose_action', { case_id: other, action: 'release_block', event_ids: [id] }),
        say('Done.'),
      ),
    )
    expect(steps[1]).toMatchObject({ tool: 'propose_action', ok: false })
  })

  it('survives a bad tool name and bad arguments', async () => {
    const { steps, answer } = await ask(
      scripted(call('delete_everything', {}), call('get_item_trace', { case_id: 'x' }), trace(), say('F1')),
    )
    expect(steps.map((x) => x.ok)).toEqual([false, false, true])
    expect(answer.mode).toBe('model')
  })

  it('stops after the step limit and gives the last request no tools', async () => {
    const model = scripted(trace())
    const { answer } = await ask(model)
    expect(model.requests).toHaveLength(MAX_STEPS)
    expect(model.requests.at(-1)!.tools).toBeNull()
    expect(answer.mode).toBe('rules')
  })

  it('answers about the work queue', async () => {
    const model = scripted(call('summarize_queue', {}), say('F3'))
    const { steps, answer } = await ask(model, randomUUID(), { queue: true })
    expect(answer.segments[0]!.text).toContain('has the most of them')
    expect(steps[0]).toMatchObject({ tool: 'summarize_queue', ok: true })
  })

  it('caches an answer per item and makes the proposal again for a new visitor', async () => {
    const question = 'Why is it blocked?'
    const first = scripted(
      trace(),
      call('propose_action', {
        case_id: caseId,
        action: 'release_block',
        event_ids: [release],
      }),
      say('F5'),
    )
    const a = await ask(first, question)
    const second = scripted(new Error('must not be called'))
    const b = await ask(second, '  why IS it blocked?'.trim())
    expect(second.requests).toHaveLength(0)
    expect(b.answer.cached).toBe(true)
    expect(b.answer.proposals[0]!.id).not.toBe(a.answer.proposals[0]!.id)
  })
})

describe('rule-based fallback', () => {
  it('answers without a model, from the same tools, and says so', async () => {
    const { steps, answer } = await ask(null)
    expect(answer.mode).toBe('rules')
    expect(answer.note).toContain('Rule-based')
    expect(steps.map((x) => x.tool)).toContain('vendor_history')
    expect(answer.segments.some((x) => x.eventIds.includes(release))).toBe(true)
    expect(answer.proposals[0]!.source).toBe('rules')
  })

  it('takes over when the daily limit is used up, without calling the model', async () => {
    await db.delete(s.usageCounters)
    const model = scripted(say('x'))
    const { answer } = await ask(model, randomUUID(), { daily: 0 })
    expect(model.requests).toHaveLength(0)
    expect(answer.note).toContain('used up')
  })

  it('takes over when the model fails', async () => {
    const { answer } = await ask(scripted(new ModelError(429)))
    expect(answer.mode).toBe('rules')
    expect(answer.note).toContain('could not be reached')
  })

  it('explains the queue', async () => {
    const { answer } = await ask(null, 'Where to start?', { queue: true })
    expect(answer.segments).toHaveLength(5)
  })
})

describe('model client', () => {
  it('needs both a key and a model name', () => {
    expect(groqModel({})).toBeNull()
    expect(groqModel({ GROQ_API_KEY: 'test-key' })).toBeNull()
  })

  it('sends the key only as a header to Groq and reads tool calls', async () => {
    let sent: { url: string; init: RequestInit } | undefined
    const model = groqModel({ GROQ_API_KEY: 'test-key', GROQ_MODEL: 'm' }, async (url, init) => {
      sent = { url: String(url), init: init! }
      return Response.json({ choices: [{ message: { content: 'hi' } }] })
    })!
    expect(await model.chat([], null)).toEqual({ content: 'hi', toolCalls: [] })
    expect(sent!.url).toBe('https://api.groq.com/openai/v1/chat/completions')
    expect(String(sent!.init.body)).not.toContain('test-key')
  })
})

describe('question input', () => {
  it('needs exactly one subject and a short question', () => {
    expect(askSchema.safeParse({ question: 'x' }).success).toBe(false)
    expect(askSchema.safeParse({ question: 'x', caseId, queue: {} }).success).toBe(false)
    expect(askSchema.safeParse({ question: 'x'.repeat(301), caseId }).success).toBe(false)
  })
})
