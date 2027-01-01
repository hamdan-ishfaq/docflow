/**
 * What a supplier may be told about its own purchase order. Code writes every
 * sentence from the events. Left out on purpose: user IDs, control findings about
 * the buyer's own staff, other suppliers and advice on what to do internally.
 */
import { and, asc, eq } from 'drizzle-orm'
import { date, REASONS } from '@/lib/labels'
import * as s from '../db/schema'
import type { Db } from '../db/types'
import { getItem, type ItemDetail } from './items'

export const MAX_ANSWER = 2000
const MAX_ITEMS = 10

export const NOTE =
  'Historical sample data (BPI Challenge 2019): this is the state when the log ends. No SAP system is connected.'

/** 'unclear': fewer payments than invoices, or an invoice was cancelled and nothing paid. */
export type Payment = 'paid' | 'blocked' | 'not_paid' | 'unclear' | 'not_invoiced' | 'deleted'

/** Findings about the documents themselves. Others are the buyer's internal matters. */
const SUPPLIER_REASONS = ['INVOICE_BEFORE_GR', 'VALUE_EXCEEDS_GR', 'UNEXPECTED_INVOICE']

type Event = ItemDetail['events'][number]

function state({ item, events }: ItemDetail) {
  const of = (...classes: string[]) => events.filter((e) => classes.includes(e.eventClass))
  const invoices = of('ir', 'subsequent_ir')
  const payments = of('clear')
  // Events are in time order, so the last one says whether a block still stands.
  const block = of('block_set', 'block_release').at(-1)
  const cancelled = of('ir_cancel', 'subsequent_ir_cancel').length > 0
  const payment: Payment =
    item.status === 'CLOSED'
      ? 'deleted'
      : block?.eventClass === 'block_set' && payments.length < Math.max(invoices.length, 1)
        ? 'blocked'
        : payments.length > 0
          ? payments.length < invoices.length
            ? 'unclear'
            : 'paid'
          : invoices.length === 0
            ? 'not_invoiced'
            : cancelled
              ? 'unclear'
              : 'not_paid'
  return { of, invoices, payments, block, payment }
}

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`

function explain(detail: ItemDetail) {
  const { of, invoices, payments, block, payment } = state(detail)
  const facts: string[] = []
  const cited = new Map<number, Event>()
  const add = (text: string, ...events: (Event | undefined)[]) => {
    facts.push(text)
    for (const e of events) if (e) cited.set(e.eventId, e)
  }
  const invoice = invoices[0]
  const paid = payments.at(-1)
  const removed = block?.eventClass === 'block_release' ? block : undefined

  if (payment === 'deleted') add('This order line was deleted.', of('po_delete').at(-1))
  if (payment === 'blocked')
    add(`Not paid: a payment block was set on ${date(block!.ts)} and the log shows no removal.`, block)
  if (payment === 'not_paid') add('The log shows an invoice and no payment.', invoice)
  if (payment === 'paid') add(`The log shows a payment on ${date(paid!.ts)}.`, paid)
  if (payment === 'unclear')
    add(
      paid
        ? `Not every invoice has a payment in the log. The last payment was on ${date(paid.ts)}.`
        : 'No payment is recorded, and an invoice was cancelled.',
      paid,
    )
  if (payment === 'not_invoiced') {
    const sent = of('vendor_invoice')[0]
    add(
      sent
        ? `The supplier's invoice is noted on ${date(sent.ts)}, but no invoice receipt is recorded, so there is nothing to pay yet.`
        : 'No invoice receipt is recorded for this item, so there is nothing to pay yet.',
      sent,
    )
  }

  const receipts = of('gr')
  const goods = receipts[0]
  const service = of('ses')[0]
  if (goods)
    add(
      receipts.length > 1
        ? `The first of ${receipts.length} goods receipts is dated ${date(goods.ts)}.`
        : `The goods arrived on ${date(goods.ts)}.`,
      goods,
    )
  else if (service) add(`A service entry sheet was recorded on ${date(service.ts)}.`, service)
  else add('The log shows no goods receipt for this item.')
  if (invoice)
    add(
      `The ${invoices.length > 1 ? 'first invoice' : 'invoice'} was entered on ${date(invoice.ts)}.`,
      invoice,
    )
  if (goods && invoice && Date.parse(invoice.ts) < Date.parse(goods.ts))
    add('The invoice came before the goods receipt.', invoice, goods)
  if (invoices.length > 1 || payments.length > 1)
    add(
      `This item has ${plural(invoices.length, 'invoice receipt')} and ${plural(payments.length, 'payment')}. The log does not say which payment covers which invoice.`,
    )
  const cancelled = of('gr_cancel', 'ir_cancel', 'subsequent_ir_cancel')
  if (cancelled.length > 0)
    add(
      `The log also shows ${plural(cancelled.length, 'cancellation')} of a goods or invoice receipt, so a person should check which documents still count.`,
      cancelled.at(-1),
    )
  if (removed) add(`A payment block was removed on ${date(removed.ts)}.`, removed)
  if (SUPPLIER_REASONS.includes(detail.item.reasonCode))
    add(
      REASONS[detail.item.reasonCode]!.plain,
      ...detail.events.filter((e) => e.proves.includes(detail.item.reasonCode)).slice(0, 2),
    )
  if (block) add('The log does not say why the invoice was blocked.')
  else if (payment === 'not_paid') add('The log shows no payment block and does not say why it is unpaid.')

  return {
    payment,
    facts,
    evidence: [...cited.values()]
      .sort((a, b) => Date.parse(a.ts) - Date.parse(b.ts) || a.eventId - b.eventId)
      .map((e) => ({ event_id: e.eventId, activity: e.activity, date: date(e.ts) })),
  }
}

/**
 * The items of one order, only if it belongs to this supplier. An unknown order and
 * another supplier's order both give an empty list.
 */
async function orderItems(db: Db, supplier: string, order: string) {
  return db
    .select({ caseId: s.items.caseId, item: s.items.ebelp })
    .from(s.items)
    .where(and(eq(s.items.vendor, supplier), eq(s.items.ebeln, order)))
    .orderBy(asc(s.items.ebelp))
}

export async function lookupPurchaseOrder(db: Db, supplier: string, order: string) {
  const rows = await orderItems(db, supplier, order)
  if (rows.length === 0) return null
  const items = []
  for (const row of rows.slice(0, MAX_ITEMS)) {
    const { invoices, payments, payment } = state((await getItem(db, row.caseId))!)
    items.push({
      item: row.item,
      payment,
      invoiced_on: invoices[0] ? date(invoices[0].ts) : null,
      paid_on: payments.length > 0 ? date(payments.at(-1)!.ts) : null,
    })
  }
  return { purchase_order: order, item_count: rows.length, items, note: NOTE }
}

const NEEDS_ATTENTION: Payment[] = [
  'blocked',
  'not_paid',
  'unclear',
  'not_invoiced',
  'paid',
  'deleted',
]

/**
 * Why one item is or is not paid. Without an item number: the first blocked one,
 * then the first unpaid one.
 */
export async function explainInvoiceBlock(db: Db, supplier: string, order: string, item?: string) {
  const rows = await orderItems(db, supplier, order)
  const wanted = item ? rows.filter((r) => r.item === item.padStart(5, '0')) : rows.slice(0, MAX_ITEMS)
  if (wanted.length === 0) return null
  const found = []
  for (const row of wanted) found.push({ row, ...explain((await getItem(db, row.caseId))!) })
  const rank = (p: Payment) => NEEDS_ATTENTION.indexOf(p)
  const [first] = found.sort((a, b) => rank(a.payment) - rank(b.payment))
  const { row, payment, facts, evidence } = first!
  const others = rows.filter((r) => r.item !== row.item)
  return {
    purchase_order: order,
    item: row.item,
    payment,
    facts,
    evidence,
    ...(others.length > 0
      ? { other_items: others.slice(0, MAX_ITEMS).map((r) => r.item), other_item_count: others.length }
      : {}),
    note: NOTE,
  }
}
