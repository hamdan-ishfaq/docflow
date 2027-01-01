import { randomUUID } from 'node:crypto'
import { beforeAll, describe, expect, it } from 'vitest'
import { eq } from 'drizzle-orm'
import * as s from '@/server/db/schema'
import type { Db } from '@/server/db/types'
import { createProposal, decide, listProposals } from '@/server/services/approvals'
import { getItem } from '@/server/services/items'
import { getMeta } from '@/server/services/overview'
import { testDb } from './helpers'

let db: Db
let caseId: string
let eventIds: number[]
beforeAll(async () => {
  db = await testDb()
  caseId = (await getMeta(db)).guidedCaseId
  const { events } = (await getItem(db, caseId))!
  eventIds = events.filter((e) => e.proves.length).map((e) => e.eventId)
})

const propose = (visitorId: string = randomUUID()) =>
  createProposal(db, {
    visitorId,
    caseId,
    action: 'release_block',
    rationale: 'test',
    eventIds,
    source: 'person',
  }).then((p) => ({ visitorId, proposalId: p.id }))

const runs = (proposalId: number) =>
  db.select().from(s.actionRuns).where(eq(s.actionRuns.proposalId, proposalId))

describe('proposals', () => {
  it('returns the same proposal when asked twice', async () => {
    const first = await propose()
    expect((await propose(first.visitorId)).proposalId).toBe(first.proposalId)
    expect(await listProposals(db, first.visitorId, caseId)).toHaveLength(1)
  })

  it('refuses an action that does not fit, and proof from another item', async () => {
    const base = { visitorId: randomUUID(), caseId, rationale: 'x', source: 'person' as const }
    await expect(
      createProposal(db, { ...base, action: 'ask_credit_note', eventIds }),
    ).rejects.toMatchObject({ status: 422 })
    await expect(
      createProposal(db, { ...base, action: 'release_block', eventIds: [1] }),
    ).rejects.toMatchObject({ status: 422 })
  })
})

describe('approval runs at most once', () => {
  it('replays the same request without a second run', async () => {
    const p = await propose()
    const input = { ...p, decision: 'approve' as const, idempotencyKey: randomUUID() }
    expect((await decide(db, input)).replayed).toBe(false)
    const again = await decide(db, input)
    expect(again.replayed).toBe(true)
    expect(again.proposal.result).toContain('Simulated')
    expect(await runs(p.proposalId)).toHaveLength(1)
    expect(again.proposal.audit).toHaveLength(3)
  })

  it('runs once when many approvals arrive together', async () => {
    const p = await propose()
    const results = await Promise.allSettled(
      Array.from({ length: 8 }, () =>
        decide(db, { ...p, decision: 'approve', idempotencyKey: randomUUID() }),
      ),
    )
    expect(results.filter((r) => r.status === 'fulfilled')).toHaveLength(1)
    expect(await runs(p.proposalId)).toHaveLength(1)
  })

  it('cannot approve after a rejection', async () => {
    const p = await propose()
    await decide(db, { ...p, decision: 'reject', idempotencyKey: randomUUID() })
    await expect(
      decide(db, { ...p, decision: 'approve', idempotencyKey: randomUUID() }),
    ).rejects.toMatchObject({ status: 409 })
    expect(await runs(p.proposalId)).toHaveLength(0)
  })

  it('does not let one key decide two proposals', async () => {
    const key = randomUUID()
    const [a, b] = [await propose(), await propose()]
    await decide(db, { ...a, decision: 'approve', idempotencyKey: key })
    await expect(decide(db, { ...b, decision: 'approve', idempotencyKey: key })).rejects.toThrow()
    expect(await runs(b.proposalId)).toHaveLength(0)
  })

  it('hides a proposal from another visitor', async () => {
    const p = await propose()
    await expect(
      decide(db, { ...p, visitorId: randomUUID(), decision: 'approve', idempotencyKey: randomUUID() }),
    ).rejects.toMatchObject({ status: 404 })
  })

  it('is also enforced by the database itself', async () => {
    const p = await propose()
    const row = { proposalId: p.proposalId, result: 'x' }
    await db.insert(s.actionRuns).values(row)
    await expect(db.insert(s.actionRuns).values(row)).rejects.toThrow()
  })
})
