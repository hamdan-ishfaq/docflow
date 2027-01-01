/** The only things that can be proposed. None of them touches a real system. */
export const ACTIONS = {
  release_block: {
    label: 'Release the payment block',
    detail: 'Check that the goods arrived and the price is right, then let the invoice be paid.',
    result: 'Simulated: the payment block would be removed (SAP transaction MRBR).',
  },
  ask_credit_note: {
    label: 'Ask the supplier for a credit note',
    detail: 'A credit note is the supplier’s document that lowers what is owed.',
    result: 'Simulated: a credit note request would be sent to the supplier.',
  },
  switch_gr_based_iv: {
    label: 'Switch to GR-based invoice check',
    detail: 'A setting (SAP: WEBRE) so that an invoice is only accepted after the goods arrive.',
    result: 'Simulated: the setting would be proposed for this supplier’s next orders.',
  },
  tolerance_review: {
    label: 'Review the tolerance limits',
    detail: 'Tolerance limits say how big a difference is allowed before SAP blocks an invoice.',
    result: 'Simulated: a review task for the tolerance limits (SAP: OMR6) would be opened.',
  },
} as const

export type ActionId = keyof typeof ACTIONS
export const ACTION_IDS = Object.keys(ACTIONS) as [ActionId, ...ActionId[]]

const ALLOWED: Record<string, ActionId[]> = {
  BLOCKED_THEN_RELEASED: ['release_block', 'tolerance_review'],
  CLEARED_BEFORE_GR: ['switch_gr_based_iv'],
  VALUE_EXCEEDS_GR: ['ask_credit_note', 'tolerance_review'],
  INVOICE_BEFORE_GR: ['switch_gr_based_iv'],
  UNEXPECTED_INVOICE: ['ask_credit_note'],
}

/** What makes sense for an item with this reason. The first is the default proposal. */
export const allowedActions = (reasonCode: string): ActionId[] => ALLOWED[reasonCode] ?? []
