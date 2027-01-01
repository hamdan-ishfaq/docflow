import { and, asc, count, desc, eq, ilike, or, sql, type SQL } from 'drizzle-orm'
import type { AnyPgColumn } from 'drizzle-orm/pg-core'
import { z } from 'zod'
import * as s from '../db/schema'
import type { Db } from '../db/types'

export const PAGE_SIZE = 25
export const caseIdSchema = z.string().regex(/^\d{1,12}_\d{1,6}$/)

const SORTS = {
  waited: s.items.blockedDays,
  invoiced: s.items.invoicedAt,
  vendor: s.items.vendorName,
  order: s.items.caseId,
} as const

/** URL parameters are user input: anything invalid falls back to the default. */
const optional = z.string().trim().max(60).optional().catch(undefined)
export const queueSchema = z.object({
  q: optional,
  status: z.enum(['EXCEPTION', 'CLEAN', 'OPEN', 'CLOSED', 'ALL']).catch('EXCEPTION'),
  reason: optional,
  flag: optional,
  vendor: optional,
  area: optional,
  sort: z.enum(['waited', 'invoiced', 'vendor', 'order']).catch('waited'),
  dir: z.enum(['asc', 'desc']).catch('desc'),
  page: z.coerce.number().int().min(1).max(100_000).catch(1),
})
export type QueueQuery = z.infer<typeof queueSchema>

function conditions(query: QueueQuery): SQL | undefined {
  const list: (SQL | undefined)[] = []
  if (query.status !== 'ALL') list.push(eq(s.items.status, query.status))
  if (query.reason) list.push(eq(s.items.reasonCode, query.reason))
  if (query.flag) list.push(sql`${query.flag} = any(${s.items.flagCodes})`)
  if (query.vendor) list.push(eq(s.items.vendorName, query.vendor))
  if (query.area) list.push(eq(s.items.spendArea, query.area))
  if (query.q) {
    const like = `%${query.q.replace(/[\\%_]/g, '\\$&')}%`
    list.push(or(ilike(s.items.caseId, like), ilike(s.items.vendorName, like)))
  }
  return and(...list)
}

export async function listQueue(db: Db, query: QueueQuery) {
  const where = conditions(query)
  const [total] = await db.select({ n: count() }).from(s.items).where(where)
  const n = total?.n ?? 0
  const pages = Math.max(1, Math.ceil(n / PAGE_SIZE))
  const page = Math.min(query.page, pages)
  const column = SORTS[query.sort]
  const direction = query.dir === 'asc' ? asc(column) : desc(column)
  const rows = await db
    .select()
    .from(s.items)
    .where(where)
    .orderBy(sql`${direction} nulls last`, asc(s.items.caseId))
    .limit(PAGE_SIZE)
    .offset((page - 1) * PAGE_SIZE)
  return { total: n, page, pages, rows }
}

/** Counts and the longest-waiting items for one filter: what the agent sees of a queue. */
export async function queueSummary(db: Db, query: QueueQuery) {
  const where = conditions(query)
  const [head] = await db
    .select({
      items: count(),
      medianWaitDays: sql<
        number | null
      >`percentile_cont(0.5) within group (order by ${s.items.blockedDays})`,
    })
    .from(s.items)
    .where(where)
  const top = (column: AnyPgColumn<{ data: string }>) =>
    db
      .select({ name: column, items: count() })
      .from(s.items)
      .where(where)
      .groupBy(column)
      .orderBy(desc(count()), asc(column))
      .limit(3)
  const longest = await db
    .select({
      caseId: s.items.caseId,
      vendorName: s.items.vendorName,
      reasonCode: s.items.reasonCode,
      blockedDays: s.items.blockedDays,
    })
    .from(s.items)
    .where(where)
    .orderBy(sql`${s.items.blockedDays} desc nulls last`, asc(s.items.caseId))
    .limit(3)
  return {
    items: head?.items ?? 0,
    medianWaitDays: head?.medianWaitDays == null ? null : round(Number(head.medianWaitDays)),
    byReason: await top(s.items.reasonCode),
    byVendor: await top(s.items.vendorName),
    longestWaiting: longest,
  }
}

export async function filterOptions(db: Db) {
  const values = async (column: AnyPgColumn<{ data: string }>) =>
    (await db.selectDistinct({ v: column }).from(s.items).orderBy(asc(column)))
      .map((r) => r.v)
      .filter(Boolean)
  const flags = await db
    .selectDistinct({ v: s.itemFlags.code })
    .from(s.itemFlags)
    .orderBy(asc(s.itemFlags.code))
  return {
    reasons: await values(s.items.reasonCode),
    areas: await values(s.items.spendArea),
    vendors: await values(s.items.vendorName),
    flags: flags.map((f) => f.v),
  }
}

export async function getItem(db: Db, caseId: string) {
  const [item] = await db.select().from(s.items).where(eq(s.items.caseId, caseId))
  if (!item) return null
  const rows = await db
    .select()
    .from(s.events)
    .where(eq(s.events.caseId, caseId))
    .orderBy(asc(s.events.ts), asc(s.events.seq), asc(s.events.eventId))
  const marks = await db
    .select()
    .from(s.evidence)
    .where(eq(s.evidence.caseId, caseId))
    .orderBy(asc(s.evidence.eventId), asc(s.evidence.code))
  const events = rows.map((e) => ({
    ...e,
    proves: marks.filter((m) => m.eventId === e.eventId).map((m) => m.code),
  }))
  return { item, events }
}
export type ItemDetail = NonNullable<Awaited<ReturnType<typeof getItem>>>

/** Other items with the same reason, from the same supplier first, then the same spend area. */
export async function similarItems(db: Db, caseId: string, limit = 5) {
  const [item] = await db.select().from(s.items).where(eq(s.items.caseId, caseId))
  if (!item) return null
  const found = await db
    .select({
      caseId: s.items.caseId,
      vendorName: s.items.vendorName,
      spendArea: s.items.spendArea,
      blockedDays: s.items.blockedDays,
    })
    .from(s.items)
    .where(
      and(
        eq(s.items.reasonCode, item.reasonCode),
        or(eq(s.items.vendor, item.vendor), eq(s.items.spendArea, item.spendArea)),
        sql`${s.items.caseId} <> ${caseId}`,
      ),
    )
    .orderBy(sql`(${s.items.vendor} = ${item.vendor}) desc`, asc(s.items.caseId))
    .limit(limit)
  return { reasonCode: item.reasonCode, items: found }
}

export async function vendorHistory(db: Db, vendorName: string) {
  const [row] = await db
    .select({
      items: count(),
      exceptions: sql<number>`count(*) filter (where ${s.items.status} = 'EXCEPTION')`,
      blocked: sql<number>`count(*) filter (where 'BLOCKED_THEN_RELEASED' = any(${s.items.flagCodes}))`,
      medianWaitDays: sql<
        number | null
      >`percentile_cont(0.5) within group (order by ${s.items.blockedDays}) filter (where 'BLOCKED_THEN_RELEASED' = any(${s.items.flagCodes}))`,
    })
    .from(s.items)
    .where(eq(s.items.vendorName, vendorName))
  const items = Number(row?.items ?? 0)
  if (items === 0) return null
  const blocked = Number(row?.blocked)
  return {
    vendorName,
    data: 'sample' as const,
    items,
    exceptions: Number(row?.exceptions),
    blocked,
    blockRatePct: round((100 * blocked) / items),
    medianWaitDays: row?.medianWaitDays == null ? null : round(Number(row.medianWaitDays)),
  }
}

export async function configAdvice(db: Db, spendArea: string) {
  const rows = await db
    .select()
    .from(s.configAdvice)
    .where(eq(s.configAdvice.spendArea, spendArea))
    .orderBy(asc(s.configAdvice.flow))
  return { spendArea, data: 'sample' as const, rows }
}

export const round = (value: number) => Math.round(value * 10) / 10
