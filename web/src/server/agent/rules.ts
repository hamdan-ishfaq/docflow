import { allowedActions } from '@/lib/actions'
import { getItem } from '../services/items'
import type { Fact } from './facts'
import type { ToolContext, createToolbox } from './tools'
import type { Step } from './types'

type Toolbox = ReturnType<typeof createToolbox>

const pick = (facts: Fact[], kinds: string[]) =>
  kinds.flatMap((kind) => facts.find((f) => f.kind === kind) ?? [])

/** The answer without a model: the same tools and the same facts, in a fixed order. */
export async function explainItem(
  context: ToolContext,
  toolbox: Toolbox,
  caseId: string,
  onStep: (step: Step) => void,
  { propose = true } = {},
): Promise<Fact[]> {
  const run = async (name: string, args: unknown) => onStep((await toolbox.execute(name, args)).step)
  await run('get_item_trace', { case_id: caseId })
  const detail = await getItem(context.db, caseId)
  if (!detail) return []
  const { item, events } = detail
  const kinds =
    item.reasonCode === 'BLOCKED_THEN_RELEASED'
      ? ['goods', 'invoice', 'release', 'paid', 'no_reason']
      : ['status']
  if (item.status === 'EXCEPTION') {
    await run('vendor_history', { vendor: item.vendorName })
    await run('config_advice', { spend_area: item.spendArea })
    const action = allowedActions(item.reasonCode)[0]
    const proof = events.filter((e) => e.proves.length > 0).map((e) => e.eventId)
    if (propose && action && proof.length > 0)
      await run('propose_action', { case_id: caseId, action, event_ids: proof })
    kinds.push('vendor', 'advice', 'action')
  }
  return pick(toolbox.facts, kinds)
}

export async function explainQueue(
  toolbox: Toolbox,
  onStep: (step: Step) => void,
): Promise<Fact[]> {
  onStep((await toolbox.execute('summarize_queue', {})).step)
  return pick(toolbox.facts, ['count', 'reason', 'top_vendor', 'wait', 'longest'])
}
