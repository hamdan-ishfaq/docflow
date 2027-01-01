import { ACTIONS, allowedActions } from '@/lib/actions'
import { date, days, REASONS, reasonShort } from '@/lib/labels'
import { getItem, queueSummary } from '../services/items'
import type { ToolContext, createToolbox } from './tools'
import type { Step } from './types'

type Toolbox = ReturnType<typeof createToolbox>

/**
 * The answer without a model: the same tools, fixed sentences. The text goes
 * through the same citation check as a model answer.
 */
export async function explainItem(
  context: ToolContext,
  toolbox: Toolbox,
  caseId: string,
  onStep: (step: Step) => void,
  { propose = true } = {},
): Promise<string> {
  const run = async (name: string, args: unknown) => {
    const result = await toolbox.execute(name, args)
    onStep(result.step)
    return result.output
  }
  await run('get_item_trace', { case_id: caseId })
  const detail = await getItem(context.db, caseId)
  if (!detail) return 'There is no item with this number.'
  const { item, events } = detail
  const first = (...classes: string[]) => events.find((e) => classes.includes(e.eventClass))
  const cite = (...list: ({ eventId: number } | undefined)[]) =>
    list.flatMap((e) => (e ? [`[E${e.eventId}]`] : [])).join(' ')

  const lines: string[] = []
  const gr = first('gr')
  const invoice = first('ir', 'subsequent_ir')
  const release = first('block_release')
  const clear = first('clear')
  if (item.reasonCode === 'BLOCKED_THEN_RELEASED') {
    if (gr) lines.push(`The goods arrived on ${date(gr.ts)}. ${cite(gr)}`)
    if (invoice) lines.push(`The invoice was entered on ${date(invoice.ts)}. ${cite(invoice)}`)
    if (release)
      lines.push(
        `SAP had blocked it: the block was removed on ${date(release.ts)}${item.blockedDays === null ? '' : `, after ${days(item.blockedDays)}`}. ${cite(release)}`,
      )
    if (clear) lines.push(`The invoice was paid on ${date(clear.ts)}. ${cite(clear)}`)
    lines.push(
      'The log does not say why SAP blocked it, so a person must check the price and the quantity.',
    )
  } else {
    const proof = events.filter((e) => e.proves.length > 0)
    const plain = REASONS[item.reasonCode]?.plain ?? reasonShort(item.reasonCode)
    lines.push(proof.length ? `${plain.replace(/\.$/, '')}. ${cite(...proof)}` : plain)
  }

  if (item.status === 'EXCEPTION') {
    await run('vendor_history', { vendor: item.vendorName })
    const history = await run('config_advice', { spend_area: item.spendArea })
    const advice = (history as { rows?: { toleranceAdvice: string | null; flow: string }[] }).rows
    const row = advice?.find((r) => r.flow === item.flow && r.toleranceAdvice)
    if (row)
      lines.push(
        `Many invoices in ${item.spendArea} are blocked, so the tolerance limits should be reviewed. [config_advice]`,
      )
    const action = allowedActions(item.reasonCode)[0]
    const proof = events.filter((e) => e.proves.length > 0).map((e) => e.eventId)
    if (action && proof.length > 0) {
      if (propose)
        await run('propose_action', {
          case_id: caseId,
          action,
          event_ids: proof,
        })
      lines.push(`Next step: ${ACTIONS[action].label.toLowerCase()}. ${cite(release ?? clear)}`)
    }
  }
  return lines.join('\n')
}

export async function explainQueue(
  context: ToolContext,
  toolbox: Toolbox,
  onStep: (step: Step) => void,
): Promise<string> {
  const result = await toolbox.execute('summarize_queue', {})
  onStep(result.step)
  const summary = await queueSummary(context.db, context.queue!)
  if (summary.items === 0) return 'No items match these filters. [summarize_queue]'
  const lines = [`${summary.items} items match these filters. [summarize_queue]`]
  const reason = summary.byReason[0]!
  lines.push(
    `The most common finding is "${reasonShort(reason.name).toLowerCase()}", with ${reason.items} items. [summarize_queue]`,
  )
  const vendor = summary.byVendor[0]!
  lines.push(`${vendor.name} has the most of them: ${vendor.items}. [summarize_queue]`)
  if (summary.medianWaitDays !== null)
    lines.push(`The typical (median) wait was ${summary.medianWaitDays} days. [summarize_queue]`)
  const longest = summary.longestWaiting[0]
  if (longest?.blockedDays != null) {
    const trace = await toolbox.execute('get_item_trace', { case_id: longest.caseId })
    onStep(trace.step)
    const detail = await getItem(context.db, longest.caseId)
    const proof = detail!.events.filter((e) => e.proves.length > 0)
    lines.push(
      `Start with item ${longest.caseId}: it waited ${longest.blockedDays} days. ${proof.map((e) => `[E${e.eventId}]`).join(' ')}`,
    )
  }
  return lines.join('\n')
}
