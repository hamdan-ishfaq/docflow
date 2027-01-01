import { ACTIONS, allowedActions } from '@/lib/actions'
import { date, days, flagLabel, REASONS, reasonShort } from '@/lib/labels'
import type {
  configAdvice,
  ItemDetail,
  queueSummary,
  similarItems,
  vendorHistory,
} from '../services/items'
import type { ToolName } from './types'

/**
 * One sentence written here, from the data. The model never writes a sentence
 * that is shown: it can only choose facts by ID, so it cannot state something
 * the log does not say.
 */
export type NewFact = { kind: string; text: string; eventIds?: number[] }
export type Fact = { id: string; kind: string; text: string; eventIds: number[]; tool: ToolName }

const lower = (text: string) => text.charAt(0).toLowerCase() + text.slice(1)

export function itemFacts({ item, events }: ItemDetail): NewFact[] {
  const first = (...classes: string[]) => events.find((e) => classes.includes(e.eventClass))
  const provenBy = (code: string) =>
    events.filter((e) => e.proves.includes(code)).map((e) => e.eventId)
  const goods = first('gr')
  const invoice = first('ir', 'subsequent_ir')
  const release = first('block_release')
  const paid = first('clear')
  const blocked = item.flagCodes.includes('BLOCKED_THEN_RELEASED')
  const facts: NewFact[] = [
    {
      kind: 'status',
      text: REASONS[item.reasonCode]?.plain ?? `${reasonShort(item.reasonCode)}.`,
      eventIds: provenBy(item.reasonCode),
    },
  ]
  if (goods)
    facts.push({ kind: 'goods', text: `The goods arrived on ${date(goods.ts)}.`, eventIds: [goods.eventId] })
  else facts.push({ kind: 'goods', text: 'The log shows no goods receipt for this item.' })
  if (invoice)
    facts.push({
      kind: 'invoice',
      text: `The invoice was entered on ${date(invoice.ts)}.`,
      eventIds: [invoice.eventId],
    })
  else facts.push({ kind: 'invoice', text: 'The log shows no invoice receipt for this item.' })
  if (goods && invoice) {
    const gap = Date.parse(invoice.ts) - Date.parse(goods.ts)
    if (gap !== 0)
      facts.push({
        kind: 'order',
        text:
          gap > 0
            ? 'The goods receipt came before the invoice.'
            : 'The invoice came before the goods receipt.',
        eventIds: [goods.eventId, invoice.eventId],
      })
  }
  if (release)
    facts.push({
      kind: 'release',
      text: `SAP had blocked it: the block was removed on ${date(release.ts)}${item.blockedDays === null ? '' : `, after ${days(item.blockedDays)}`}.`,
      eventIds: [release.eventId],
    })
  if (paid)
    facts.push({ kind: 'paid', text: `The invoice was paid on ${date(paid.ts)}.`, eventIds: [paid.eventId] })
  for (const code of item.flagCodes.filter((c) => c !== item.reasonCode))
    facts.push({ kind: 'flag', text: `Also found: ${lower(flagLabel(code))}.`, eventIds: provenBy(code) })
  if (blocked)
    facts.push({
      kind: 'no_reason',
      text: 'The log does not say why SAP blocked it, so a person must check the price and the quantity.',
    })
  facts.push({
    kind: 'no_amounts',
    text: 'The publisher changed the amounts in this log, so real prices and price differences cannot be shown.',
  })
  for (const action of allowedActions(item.reasonCode))
    facts.push({
      kind: 'action',
      text: `Possible next step: ${lower(ACTIONS[action].label)}. ${ACTIONS[action].detail}`,
      eventIds: provenBy(item.reasonCode),
    })
  return facts
}

type Found<T extends (...args: never[]) => Promise<unknown>> = NonNullable<Awaited<ReturnType<T>>>

export function similarFacts({ reasonCode, items }: Found<typeof similarItems>): NewFact[] {
  if (items.length === 0)
    return [{ kind: 'similar', text: 'The sample has no similar item at this supplier or spend area.' }]
  const list = items.map(
    (i) => `${i.caseId} (${i.vendorName}${i.blockedDays === null ? '' : `, ${days(i.blockedDays)}`})`,
  )
  return [
    {
      kind: 'similar',
      text: `Other items with the finding "${lower(reasonShort(reasonCode))}": ${list.join(', ')}.`,
    },
  ]
}

export function vendorFacts(v: Found<typeof vendorHistory>): NewFact[] {
  const facts: NewFact[] = [
    {
      kind: 'vendor',
      text: `In the sample, ${v.blocked} of ${v.items} items from ${v.vendorName} were blocked (${v.blockRatePct}%).`,
    },
  ]
  if (v.medianWaitDays !== null)
    facts.push({
      kind: 'vendor_wait',
      text: `The typical (median) wait for a blocked item from ${v.vendorName} was ${days(v.medianWaitDays)}.`,
    })
  return facts
}

/** With a flow, the advice for that flow comes first. */
export function configFacts({ spendArea, rows }: Found<typeof configAdvice>): NewFact[] {
  const facts = rows.flatMap((r): NewFact[] => [
    {
      kind: 'area',
      text: `In the sample, ${r.blockedItems} of ${r.items} items in ${spendArea} (${r.flow}) were blocked (${r.blockRatePct}%).`,
    },
    ...(r.toleranceAdvice
      ? [
          {
            kind: 'advice',
            text: `Many invoices in ${spendArea} (${r.flow}) are blocked, so the tolerance limits should be reviewed.`,
          },
        ]
      : []),
    ...(r.grIvAdvice
      ? [
          {
            kind: 'advice',
            text: `Invoices in ${spendArea} (${r.flow}) were paid before the goods arrived, so the GR-based invoice setting should be reviewed.`,
          },
        ]
      : []),
  ])
  if (!facts.some((f) => f.kind === 'advice'))
    facts.push({ kind: 'no_advice', text: `There is no setting advice for ${spendArea}.` })
  return facts
}

export function queueFacts(q: Found<typeof queueSummary>): NewFact[] {
  if (q.items === 0) return [{ kind: 'count', text: 'No items match these filters.' }]
  const facts: NewFact[] = [{ kind: 'count', text: `${q.items} items match these filters.` }]
  const reason = q.byReason[0]
  if (reason)
    facts.push({
      kind: 'reason',
      text: `The most common finding is "${lower(reasonShort(reason.name))}", with ${reason.items} items.`,
    })
  q.byVendor.forEach((v, i) =>
    facts.push({
      kind: i === 0 ? 'top_vendor' : 'vendor',
      text:
        i === 0
          ? `${v.name} has the most of them: ${v.items}.`
          : `${v.name} is number ${i + 1}, with ${v.items}.`,
    }),
  )
  if (q.medianWaitDays !== null)
    facts.push({ kind: 'wait', text: `The typical (median) wait was ${days(q.medianWaitDays)}.` })
  q.longestWaiting.forEach((item, i) => {
    if (item.blockedDays !== null)
      facts.push({
        kind: i === 0 ? 'longest' : 'long',
        text: `Item ${item.caseId} from ${item.vendorName} waited ${days(item.blockedDays)}${i === 0 ? ', the longest wait here' : ''}.`,
      })
  })
  return facts
}

/** The facts a model chose, in its order. IDs that no tool returned are ignored. */
export function chosenFacts(text: string, facts: Fact[], limit = 6): Fact[] {
  const ids = new Set((text.match(/\bF\d+\b/g) ?? []).map(String))
  return [...ids].flatMap((id) => facts.find((f) => f.id === id) ?? []).slice(0, limit)
}
