/** Plain English for the codes the rules engine returns. */
export const REASONS: Record<string, { short: string; plain: string }> = {
  BLOCKED_THEN_RELEASED: {
    short: 'Blocked for payment',
    plain:
      'SAP stopped this invoice from being paid. Someone, or an automatic job, later removed the stop (a "release").',
  },
  CLEARED_BEFORE_GR: {
    short: 'Paid before goods arrived',
    plain: 'The invoice was paid before there was any record that the goods had arrived.',
  },
  VALUE_EXCEEDS_GR: {
    short: 'Invoiced more than received',
    plain: 'The invoices add up to more than the value of the goods that arrived.',
  },
  INVOICE_BEFORE_GR: {
    short: 'Invoice came before goods',
    plain: 'This order line only allows an invoice after the goods arrive. The invoice came first.',
  },
  UNEXPECTED_INVOICE: {
    short: 'Invoice not expected',
    plain: 'Consignment stock is settled in another way, so this line should have no invoice.',
  },
  MATCHED: { short: 'Matched', plain: 'Order, goods and invoice fit together. No problem found.' },
  OPEN_AT_LOG_END: { short: 'Not finished', plain: 'The work was not finished when the log ends.' },
  PO_DELETED: { short: 'Deleted', plain: 'This order line was deleted before it was finished.' },
}

export const FLAGS: Record<string, string> = {
  BLOCKED_THEN_RELEASED: 'Blocked for payment',
  CLEARED_BEFORE_GR: 'Paid before goods arrived',
  VALUE_EXCEEDS_GR: 'Invoiced more than received',
  RETRO_PO: 'Order created after the invoice',
  SOD_CREATE_RECEIVE: 'Same person ordered and received',
  SOD_CREATE_INVOICE: 'Same person ordered and entered the invoice',
  CHANGE_AFTER_GR: 'Price or quantity changed after goods arrived',
  CHANGE_AFTER_IR: 'Price or quantity changed after the invoice',
}

export const STATUSES: Record<string, string> = {
  EXCEPTION: 'Problem',
  CLEAN: 'No problem',
  OPEN: 'Not finished',
  CLOSED: 'Deleted',
}

export const GLOSSARY: [string, string][] = [
  ['Purchase order (PO)', 'The order a company sends to a supplier. A PO item is one line of it.'],
  ['Goods receipt', 'The record that the goods arrived.'],
  ['Invoice receipt', 'The supplier’s bill is entered into SAP.'],
  ['Payment block', 'A stop mark on an invoice. A blocked invoice is not paid.'],
  ['Release', 'Removing the payment block, so the invoice can be paid.'],
  ['Clearing', 'The invoice is paid and closed.'],
]

/** The step of the document flow an event belongs to. */
export function stage(eventClass: string): string {
  if (eventClass.startsWith('po_') || eventClass.startsWith('pr_') || eventClass === 'srm')
    return 'Order'
  if (eventClass === 'order_confirmation') return 'Order'
  if (eventClass.startsWith('gr') || eventClass === 'ses') return 'Goods receipt'
  if (eventClass === 'block_set') return 'Block'
  if (eventClass === 'block_release') return 'Release'
  if (eventClass === 'clear') return 'Payment'
  return 'Invoice'
}

export const reasonShort = (code: string) => REASONS[code]?.short ?? code
export const flagLabel = (code: string) => FLAGS[code] ?? reasonShort(code)

const day = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })
const minute = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'UTC',
})
export const date = (value: string) => day.format(new Date(value))
export const dateTime = (value: string) => minute.format(new Date(value))
export const days = (value: number | null) =>
  value === null ? '–' : `${Math.round(value * 10) / 10} ${value === 1 ? 'day' : 'days'}`
export const count = (value: number) => value.toLocaleString('en-GB')
export const person = (userId: string, userKind: string) =>
  userKind === 'batch' ? `${userId} (automatic job)` : userKind === 'vendor' ? 'supplier' : userId
