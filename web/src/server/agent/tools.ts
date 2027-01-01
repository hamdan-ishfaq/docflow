import { z } from 'zod'
import { ACTION_IDS, ACTIONS, allowedActions } from '@/lib/actions'
import { days, reasonShort } from '@/lib/labels'
import type { Db } from '../db/types'
import { ActionError, createProposal, type ProposalView } from '../services/approvals'
import {
  caseIdSchema,
  configAdvice,
  getItem,
  queueSummary,
  similarItems,
  vendorHistory,
  type QueueQuery,
} from '../services/items'
import { emptySeen, numbersIn, type Seen } from './citations'
import type { Step, ToolName } from './types'

export type ToolContext = {
  db: Db
  visitorId: string
  source: 'model' | 'rules'
  /** Set when the question is about one item: proposals are limited to it. */
  caseId?: string
  /** Set when the question is about a work queue, not one item. */
  queue?: QueueQuery
}

const MAX_EVENTS = 40

const schemas = {
  get_item_trace: z.object({ case_id: caseIdSchema }),
  find_similar_items: z.object({ case_id: caseIdSchema }),
  vendor_history: z.object({ vendor: z.string().min(1).max(60) }),
  config_advice: z.object({ spend_area: z.string().min(1).max(60) }),
  propose_action: z.object({
    case_id: caseIdSchema,
    action: z.enum(ACTION_IDS),
    event_ids: z.array(z.number().int()).min(1).max(20),
  }),
  summarize_queue: z.object({}),
} satisfies Record<ToolName, z.ZodType>

const descriptions: Record<ToolName, string> = {
  get_item_trace: 'All events of one PO item, its status, and which events prove each finding.',
  find_similar_items: 'Other items with the same problem at the same supplier or spend area.',
  vendor_history: 'How often items of one supplier have a problem (sample data).',
  config_advice: 'Where settings could be reviewed in one spend area (sample data).',
  propose_action: `Propose one action for a person to approve. Nothing runs without approval. Actions: ${Object.entries(
    ACTIONS,
  )
    .map(([id, a]) => `${id} = ${a.label}`)
    .join('; ')}.`,
  summarize_queue: 'Counts and longest-waiting items of the work queue the user is looking at.',
}

export function toolDefinitions(withQueue: boolean) {
  return (Object.keys(schemas) as ToolName[])
    .filter((name) => withQueue || name !== 'summarize_queue')
    .map((name) => ({
      type: 'function' as const,
      function: {
        name,
        description: descriptions[name],
        parameters: z.toJSONSchema(schemas[name]) as Record<string, unknown>,
      },
    }))
}

export type ToolResult = { step: Step; output: unknown }

/** One run's toolbox. It remembers what was returned, for the citation check. */
export function createToolbox(context: ToolContext) {
  const { db } = context
  const seen: Seen = emptySeen()
  const proposals: ProposalView[] = []

  async function execute(name: string, args: unknown): Promise<ToolResult> {
    const fail = (tool: ToolName, message: string): ToolResult => ({
      step: { tool, input: '', found: message, ok: false },
      output: { error: message },
    })
    if (!Object.hasOwn(schemas, name)) return fail('get_item_trace', `Unknown tool ${name}.`)
    const tool = name as ToolName
    const parsed = schemas[tool].safeParse(args)
    if (!parsed.success) return fail(tool, 'The tool input was not valid.')

    const done = (input: string, found: string, output: unknown): ToolResult => {
      const known = seen.numbers.get(tool) ?? new Set<string>()
      for (const n of numbersIn(JSON.stringify(output))) known.add(n)
      seen.numbers.set(tool, known)
      return { step: { tool, input, found, ok: true }, output }
    }

    switch (tool) {
      case 'get_item_trace': {
        const { case_id } = parsed.data as z.infer<typeof schemas.get_item_trace>
        const detail = await getItem(db, case_id)
        if (!detail) return fail(tool, `No item ${case_id}.`)
        const { item, events } = detail
        // Long histories would use up the model's token allowance: send the start and all proof.
        const sent = events.filter((e, i) => i < MAX_EVENTS || e.proves.length > 0)
        for (const e of sent) seen.eventIds.add(e.eventId)
        const proof = events.filter((e) => e.proves.length > 0)
        return done(
          case_id,
          `${events.length} events; ${proof.length} of them prove a finding. Status: ${reasonShort(item.reasonCode)}.`,
          {
            case_id,
            vendor: item.vendorName,
            spend_area: item.spendArea,
            match_flow: item.flow,
            status: item.status,
            reason: item.reasonCode,
            flags: item.flagCodes,
            days_blocked: item.blockedDays,
            allowed_actions: allowedActions(item.reasonCode),
            events_not_shown: events.length - sent.length,
            events: sent.map((e) => ({
              id: `E${e.eventId}`,
              time: e.ts,
              activity: e.activity,
              by: e.userKind,
              proves: e.proves,
            })),
          },
        )
      }
      case 'find_similar_items': {
        const { case_id } = parsed.data as z.infer<typeof schemas.find_similar_items>
        const found = await similarItems(db, case_id)
        if (!found) return fail(tool, `No item ${case_id}.`)
        return done(case_id, `${found.items.length} similar items.`, found)
      }
      case 'vendor_history': {
        const { vendor } = parsed.data as z.infer<typeof schemas.vendor_history>
        const found = await vendorHistory(db, vendor)
        if (!found) return fail(tool, `No supplier ${vendor}.`)
        return done(
          vendor,
          `${found.blocked} of ${found.items} items blocked (${found.blockRatePct}%); typical wait ${days(found.medianWaitDays)}.`,
          found,
        )
      }
      case 'config_advice': {
        const { spend_area } = parsed.data as z.infer<typeof schemas.config_advice>
        const found = await configAdvice(db, spend_area)
        const advice = found.rows.flatMap((r) => [r.toleranceAdvice, r.grIvAdvice]).filter(Boolean)
        return done(
          spend_area,
          advice.length ? advice.join('; ') : 'No setting advice for this spend area.',
          found,
        )
      }
      case 'summarize_queue': {
        if (!context.queue) return fail(tool, 'There is no work queue in this question.')
        const found = await queueSummary(db, context.queue)
        return done('current filters', `${found.items} items match the filters.`, found)
      }
      case 'propose_action': {
        const input = parsed.data as z.infer<typeof schemas.propose_action>
        if (context.caseId && input.case_id !== context.caseId)
          return fail(tool, 'Refused: a proposal must be about the item on the screen.')
        const invented = input.event_ids.filter((id) => !seen.eventIds.has(id))
        if (invented.length > 0)
          return fail(tool, `Refused: events ${invented.join(', ')} were not returned by a tool.`)
        try {
          const proposal = await createProposal(db, {
            visitorId: context.visitorId,
            caseId: input.case_id,
            action: input.action,
            // Fixed text: free text from a model would bypass the citation check.
            rationale: ACTIONS[input.action].detail,
            eventIds: input.event_ids,
            source: context.source,
          })
          if (!proposals.some((p) => p.id === proposal.id)) proposals.push(proposal)
          return done(input.case_id, `Proposed: ${ACTIONS[input.action].label}. Waits for a person.`, {
            proposal_id: proposal.id,
            status: proposal.decision ?? 'waiting for a person',
          })
        } catch (error) {
          if (error instanceof ActionError) return fail(tool, `Refused: ${error.message}`)
          throw error
        }
      }
    }
  }

  return { execute, seen, proposals }
}
