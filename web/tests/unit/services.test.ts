import { beforeAll, describe, expect, it } from 'vitest'
import { eq } from 'drizzle-orm'
import * as s from '@/server/db/schema'
import { seedDb } from '@/server/db/seed'
import type { Db } from '@/server/db/types'
import {
  configAdvice,
  getItem,
  listQueue,
  PAGE_SIZE,
  queueSchema,
  queueSummary,
  similarItems,
  vendorHistory,
} from '@/server/services/items'
import { take } from '@/server/services/limits'
import { getMeta, getOverview } from '@/server/services/overview'
import { testDb } from './helpers'

let db: Db
beforeAll(async () => {
  db = await testDb()
})

const query = (input: Record<string, string> = {}) => queueSchema.parse(input)

describe('seed', () => {
  it('loads the sample once', async () => {
    expect(await db.$count(s.items)).toBe(5000)
    expect(await seedDb(db)).toBe(false)
    expect(await db.$count(s.items)).toBe(5000)
  })
})

describe('work queue', () => {
  it('shows problems first, longest wait first, one page at a time', async () => {
    const page = await listQueue(db, query())
    expect(page.rows).toHaveLength(PAGE_SIZE)
    expect(page.rows.every((r) => r.status === 'EXCEPTION')).toBe(true)
    const waits = page.rows.map((r) => r.blockedDays!)
    expect(waits).toEqual([...waits].sort((a, b) => b - a))
    expect(page.pages).toBe(Math.ceil(page.total / PAGE_SIZE))
  })

  it('pages without overlap and clamps a page that is too high', async () => {
    const one = await listQueue(db, query())
    const two = await listQueue(db, query({ page: '2' }))
    const ids = new Set(one.rows.map((r) => r.caseId))
    expect(two.rows.some((r) => ids.has(r.caseId))).toBe(false)
    expect((await listQueue(db, query({ page: '9999' }))).page).toBe(one.pages)
  })

  it('filters by reason, supplier and search text', async () => {
    const early = await listQueue(db, query({ reason: 'CLEARED_BEFORE_GR' }))
    expect(early.total).toBe(15)
    const vendor = early.rows[0]!.vendorName
    const both = await listQueue(db, query({ reason: 'CLEARED_BEFORE_GR', vendor }))
    expect(both.rows.every((r) => r.vendorName === vendor)).toBe(true)
    const one = await listQueue(db, query({ q: early.rows[0]!.caseId, status: 'ALL' }))
    expect(one.total).toBe(1)
  })

  it('treats search wildcards and SQL as plain text', async () => {
    expect((await listQueue(db, query({ q: '%' }))).total).toBe(0)
    expect((await listQueue(db, query({ q: "'; drop table items;--" }))).total).toBe(0)
    expect(await db.$count(s.items)).toBe(5000)
  })

  it('falls back to defaults for invalid parameters', () => {
    expect(query({ sort: 'users', page: '-3', status: 'x', q: 'y'.repeat(99) })).toMatchObject({
      sort: 'waited',
      page: 1,
      status: 'EXCEPTION',
      q: undefined,
    })
  })

  it('summarises the same filter', async () => {
    const summary = await queueSummary(db, query())
    expect(summary.items).toBe((await listQueue(db, query())).total)
    expect(summary.longestWaiting).toHaveLength(3)
  })
})

describe('item and history', () => {
  it('returns the guided item with proof on its release event', async () => {
    const { guidedCaseId } = await getMeta(db)
    const detail = (await getItem(db, guidedCaseId))!
    expect(detail.item.reasonCode).toBe('BLOCKED_THEN_RELEASED')
    expect(detail.events).toHaveLength(6)
    const proof = detail.events.filter((e) => e.proves.length)
    expect(proof.map((e) => e.eventClass)).toEqual(['block_release'])
  })

  it('every problem item has at least one proving event', async () => {
    const problems = await db.select().from(s.items).where(eq(s.items.status, 'EXCEPTION'))
    const proven = new Set((await db.select().from(s.evidence)).map((e) => e.caseId))
    expect(problems.filter((p) => !proven.has(p.caseId))).toEqual([])
  })

  it('knows supplier history, similar items and advice', async () => {
    const { guidedCaseId } = await getMeta(db)
    const { item } = (await getItem(db, guidedCaseId))!
    const history = (await vendorHistory(db, item.vendorName))!
    expect(history.blocked).toBeLessThanOrEqual(history.items)
    expect(await vendorHistory(db, 'nobody')).toBeNull()
    expect((await similarItems(db, guidedCaseId))!.items.map((i) => i.caseId)).not.toContain(
      guidedCaseId,
    )
    const advice = await configAdvice(db, 'Packaging')
    expect(advice.rows.some((r) => r.toleranceAdvice)).toBe(true)
    expect(await getItem(db, '1_1')).toBeNull()
  })
})

describe('overview', () => {
  it('keeps sample and published figures apart', async () => {
    const o = await getOverview(db)
    expect(o.sample.items).toBe(5000)
    expect(o.fullData.items).toBe(251734)
    expect(o.fullData).toMatchObject({ medianDaysBlocked: 50.8, medianDaysMatched: 38.8 })
    expect(o.fullData.source).toBe('eval/results/rules.md')
    expect(o.byArea[0]!.ratePct).toBeGreaterThanOrEqual(o.byArea.at(-1)!.ratePct)
  })
})

describe('limits', () => {
  it('stops at the limit, also for parallel calls', async () => {
    const results = await Promise.all(Array.from({ length: 10 }, () => take(db, 'b', 'k', 3)))
    expect(results.filter(Boolean)).toHaveLength(3)
    expect(await take(db, 'b', 'other', 0)).toBe(false)
  })
})
