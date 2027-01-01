import { createHash } from 'node:crypto'
import { eq } from 'drizzle-orm'
import { z } from 'zod'
import type { ActionId } from '@/lib/actions'
import * as s from '../db/schema'
import type { Db } from '../db/types'
import { createProposal } from '../services/approvals'
import { caseIdSchema, queueSchema } from '../services/items'
import { take } from '../services/limits'
import { chosenFacts } from './facts'
import { BudgetError, runModelAgent } from './loop'
import type { ChatModel } from './model'
import { explainItem, explainQueue } from './rules'
import { createToolbox, type ToolContext } from './tools'
import { toSegment, type AgentMessage, type Answer, type Step } from './types'

export const askSchema = z
  .object({
    question: z.string().trim().min(1).max(300),
    caseId: caseIdSchema.optional(),
    queue: z.record(z.string(), z.string().max(60)).optional(),
  })
  .refine((v) => (v.caseId === undefined) !== (v.queue === undefined), {
    message: 'Ask about one item or about the queue.',
  })

type Cached = { steps: Step[]; answer: Omit<Answer, 'proposals' | 'cached'>; proposals: Propose[] }
type Propose = { caseId: string; action: ActionId; rationale: string; eventIds: number[] }

export type Limits = { daily: number; visitor: number }
export const limitsFromEnv = (env: Record<string, string | undefined> = process.env): Limits => {
  const read = (value: string | undefined, fallback: number) => {
    const n = Number(value)
    return value && Number.isInteger(n) && n >= 0 ? n : fallback
  }
  return { daily: read(env.LLM_DAILY_LIMIT, 90), visitor: read(env.LLM_VISITOR_LIMIT, 12) }
}

export async function answerQuestion({
  db,
  model,
  visitorId,
  address,
  limits,
  input,
  emit,
  today = () => new Date().toISOString().slice(0, 10),
}: {
  db: Db
  model: ChatModel | null
  visitorId: string
  /** Hashed network address, so that clearing cookies does not reset the limit. */
  address: string
  limits: Limits
  input: z.infer<typeof askSchema>
  emit: (message: AgentMessage) => void
  today?: () => string
}): Promise<void> {
  const queue = input.queue ? queueSchema.parse(input.queue) : undefined
  const steps: Step[] = []
  const onStep = (step: Step) => {
    steps.push(step)
    emit({ type: 'step', step })
  }

  const key = createHash('sha256')
    .update(
      JSON.stringify([
        model?.name,
        input.caseId ?? queue,
        input.question.toLowerCase().replace(/\s+/g, ' '),
      ]),
    )
    .digest('hex')

  if (model) {
    const [hit] = await db.select().from(s.answerCache).where(eq(s.answerCache.key, key))
    if (hit) {
      const cached = hit.value as Cached
      cached.steps.forEach(onStep)
      const proposals = []
      for (const p of cached.proposals)
        proposals.push(await createProposal(db, { ...p, visitorId, source: 'model' }))
      emit({ type: 'answer', answer: { ...cached.answer, proposals, cached: true } })
      return
    }
  }

  let fallback = 'Rule-based answer: no AI model is set up here. It does not read your question.'
  if (model) {
    const context: ToolContext = { db, visitorId, source: 'model', caseId: input.caseId, queue }
    const toolbox = createToolbox(context)
    try {
      const text = await runModelAgent({
        model,
        toolbox,
        withQueue: queue !== undefined,
        question: input.question,
        context: input.caseId
          ? `The user is looking at PO item ${input.caseId}.`
          : 'The user is looking at the work queue. Start with summarize_queue.',
        onStep,
        allowRequest: async () =>
          (await take(db, `visitor:${today()}`, visitorId, limits.visitor)) &&
          (await take(db, `address:${today()}`, address, limits.visitor * 3)) &&
          (await take(db, `model:${today()}`, 'all', limits.daily)),
      })
      const segments = chosenFacts(text, toolbox.facts).map(toSegment)
      if (segments.length > 0) {
        const answer = {
          mode: 'model' as const,
          note: `An AI model (${model.name}) chose these facts. Each sentence is written by code from the log.`,
          segments,
        }
        await db
          .insert(s.answerCache)
          .values({
            key,
            value: {
              steps,
              answer,
              proposals: toolbox.proposals.map(({ caseId, action, rationale, eventIds }) => ({
                caseId,
                action,
                rationale,
                eventIds,
              })),
            } satisfies Cached,
          })
          .onConflictDoNothing()
        emit({
          type: 'answer',
          answer: { ...answer, proposals: toolbox.proposals, cached: false },
        })
        return
      }
      fallback = 'Rule-based answer: the AI model chose no fact.'
    } catch (error) {
      if (!(error instanceof BudgetError)) console.error('agent:', (error as Error).message)
      fallback =
        error instanceof BudgetError
          ? 'Rule-based answer: the free AI allowance for today is used up.'
          : 'Rule-based answer: the AI model could not be reached.'
    }
  }

  const context: ToolContext = { db, visitorId, source: 'rules', queue }
  const toolbox = createToolbox(context)
  const facts = input.caseId
    ? await explainItem(context, toolbox, input.caseId, onStep)
    : await explainQueue(toolbox, onStep)
  emit({
    type: 'answer',
    answer: {
      mode: 'rules',
      note: fallback,
      segments: facts.map(toSegment),
      proposals: toolbox.proposals,
      cached: false,
    },
  })
}
