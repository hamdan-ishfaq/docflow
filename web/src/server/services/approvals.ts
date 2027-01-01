import { and, asc, eq, inArray } from 'drizzle-orm'
import { z } from 'zod'
import { ACTIONS, allowedActions, type ActionId } from '@/lib/actions'
import * as s from '../db/schema'
import type { Db } from '../db/types'
import { getItem } from './items'

export class ActionError extends Error {
  constructor(
    message: string,
    readonly status: 404 | 409 | 422,
  ) {
    super(message)
  }
}

export const decisionSchema = z.object({
  decision: z.enum(['approve', 'reject']),
  idempotencyKey: z.uuid(),
})

export type ProposalView = {
  id: number
  caseId: string
  action: ActionId
  rationale: string
  eventIds: number[]
  source: string
  decision: 'approve' | 'reject' | null
  result: string | null
  audit: { at: string; entry: string }[]
}

async function views(db: Db, rows: (typeof s.proposals.$inferSelect)[]): Promise<ProposalView[]> {
  if (rows.length === 0) return []
  const ids = rows.map((r) => r.id)
  const decided = await db.select().from(s.decisions).where(inArray(s.decisions.proposalId, ids))
  const runs = await db.select().from(s.actionRuns).where(inArray(s.actionRuns.proposalId, ids))
  const audit = await db
    .select()
    .from(s.auditLog)
    .where(inArray(s.auditLog.proposalId, ids))
    .orderBy(asc(s.auditLog.id))
  return rows.map((row) => ({
    id: row.id,
    caseId: row.caseId,
    action: row.action as ActionId,
    rationale: row.rationale,
    eventIds: row.eventIds,
    source: row.source,
    decision:
      (decided.find((d) => d.proposalId === row.id)?.decision as 'approve' | 'reject') ?? null,
    result: runs.find((r) => r.proposalId === row.id)?.result ?? null,
    audit: audit
      .filter((a) => a.proposalId === row.id)
      // Postgres writes "2018-01-01 00:00:00+00", which not every browser can read.
      .map((a) => ({ at: new Date(a.at).toISOString(), entry: a.entry })),
  }))
}

export async function listProposals(db: Db, visitorId: string, caseId: string) {
  const rows = await db
    .select()
    .from(s.proposals)
    .where(and(eq(s.proposals.visitorId, visitorId), eq(s.proposals.caseId, caseId)))
    .orderBy(asc(s.proposals.id))
  return views(db, rows)
}

/**
 * Record a proposal. It changes nothing until a person approves it. Asking twice
 * for the same action on the same item returns the first proposal.
 */
export async function createProposal(
  db: Db,
  input: {
    visitorId: string
    caseId: string
    action: ActionId
    rationale: string
    eventIds: number[]
    source: 'model' | 'rules' | 'person'
  },
): Promise<ProposalView> {
  const detail = await getItem(db, input.caseId)
  if (!detail) throw new ActionError('No such PO item.', 404)
  if (!allowedActions(detail.item.reasonCode).includes(input.action))
    throw new ActionError('This action does not fit the problem on this item.', 422)
  const own = new Set(detail.events.map((e) => e.eventId))
  if (input.eventIds.length === 0 || !input.eventIds.every((id) => own.has(id)))
    throw new ActionError('A proposal must point to events of this item.', 422)

  await db.transaction(async (tx) => {
    const [created] = await tx
      .insert(s.proposals)
      .values(input)
      .onConflictDoNothing()
      .returning({ id: s.proposals.id })
    if (created)
      await tx.insert(s.auditLog).values({
        proposalId: created.id,
        visitorId: input.visitorId,
        entry: `Proposed (${input.source}): ${ACTIONS[input.action].label}`,
      })
  })
  const all = await listProposals(db, input.visitorId, input.caseId)
  return all.find((p) => p.action === input.action)!
}

/**
 * Approve or reject once. Unique constraints on the proposal and on the key make
 * a second run impossible, also when two requests arrive at the same moment.
 */
export async function decide(
  db: Db,
  input: { visitorId: string; proposalId: number; decision: 'approve' | 'reject'; idempotencyKey: string },
): Promise<{ proposal: ProposalView; replayed: boolean }> {
  const [row] = await db
    .select()
    .from(s.proposals)
    .where(and(eq(s.proposals.id, input.proposalId), eq(s.proposals.visitorId, input.visitorId)))
  if (!row) throw new ActionError('No such proposal.', 404)

  const first = await db.transaction(async (tx) => {
    const [decided] = await tx
      .insert(s.decisions)
      .values({
        proposalId: row.id,
        decision: input.decision,
        idempotencyKey: input.idempotencyKey,
      })
      .onConflictDoNothing()
      .returning({ id: s.decisions.id })
    if (!decided) return false
    const log = (entry: string) =>
      tx.insert(s.auditLog).values({ proposalId: row.id, visitorId: input.visitorId, entry })
    if (input.decision === 'approve') {
      const result = ACTIONS[row.action as ActionId].result
      await tx.insert(s.actionRuns).values({ proposalId: row.id, result })
      await log('Approved by you')
      await log(`${result} No SAP system is connected.`)
    } else {
      await log('Rejected by you. Nothing was run.')
    }
    return true
  })

  if (!first) {
    const [existing] = await db
      .select()
      .from(s.decisions)
      .where(eq(s.decisions.proposalId, row.id))
    const same =
      existing?.idempotencyKey === input.idempotencyKey && existing.decision === input.decision
    if (!same) throw new ActionError('This proposal was already decided.', 409)
  }
  const [proposal] = await views(db, [row])
  return { proposal: proposal!, replayed: !first }
}
