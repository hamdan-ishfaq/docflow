import { eq, sql } from 'drizzle-orm'
import type { AnyPgColumn } from 'drizzle-orm/pg-core'
import * as s from '../db/schema'
import type { Db } from '../db/types'
import type { FullData } from '../db/seed'

const blocked = sql`'BLOCKED_THEN_RELEASED' = any(${s.items.flagCodes})`

export async function getMeta(db: Db) {
  const rows = await db.select().from(s.meta)
  const value = (key: string) => rows.find((r) => r.key === key)?.value
  return { guidedCaseId: value('guidedCaseId') as string, fullData: value('fullData') as FullData }
}

async function blockRate(db: Db, column: AnyPgColumn<{ data: string }>, minItems: number) {
  const rows = await db
    .select({
      name: column,
      items: sql<number>`count(*)::int`,
      blocked: sql<number>`(count(*) filter (where ${blocked}))::int`,
    })
    .from(s.items)
    .groupBy(column)
    .having(sql`count(*) >= ${minItems}`)
    .orderBy(sql`count(*) filter (where ${blocked}) * 1.0 / count(*) desc`, column)
    .limit(8)
  return rows.map((r) => ({ ...r, ratePct: Math.round((1000 * r.blocked) / r.items) / 10 }))
}

export async function getOverview(db: Db) {
  const median = (filter: ReturnType<typeof sql>) =>
    sql<number>`percentile_cont(0.5) within group (order by ${s.items.invoiceToClearDays}) filter (where ${filter})`
  const [head] = await db
    .select({
      items: sql<number>`count(*)::int`,
      touchless: sql<number>`(count(*) filter (where ${s.items.isTouchless}))::int`,
      clean: sql<number>`(count(*) filter (where ${s.items.status} = 'CLEAN' and ${s.items.flow} <> 'Consignment'))::int`,
      invoiced: sql<number>`(count(*) filter (where ${s.items.status} in ('CLEAN','EXCEPTION') and ${s.items.flow} <> 'Consignment'))::int`,
      blocked: sql<number>`(count(*) filter (where ${blocked}))::int`,
      daysBlocked: median(sql`${s.items.reasonCode} = 'BLOCKED_THEN_RELEASED'`),
      daysMatched: median(sql`${s.items.reasonCode} = 'MATCHED'`),
    })
    .from(s.items)
  const touchlessByFlow = await db
    .select({
      name: s.items.flow,
      items: sql<number>`count(*)::int`,
      touchless: sql<number>`(count(*) filter (where ${s.items.isTouchless}))::int`,
    })
    .from(s.items)
    .groupBy(s.items.flow)
    .orderBy(s.items.flow)
  const waits = await db
    .select({
      bucket: sql<number>`case
        when ${s.items.invoiceToClearDays} < 15 then 0
        when ${s.items.invoiceToClearDays} < 30 then 1
        when ${s.items.invoiceToClearDays} < 60 then 2
        when ${s.items.invoiceToClearDays} < 90 then 3
        else 4 end`,
      items: sql<number>`count(*)::int`,
    })
    .from(s.items)
    .where(eq(s.items.reasonCode, 'BLOCKED_THEN_RELEASED'))
    .groupBy(sql`1`)
    .orderBy(sql`1`)
  const labels = ['Under 15 days', '15 to 29 days', '30 to 59 days', '60 to 89 days', '90 or more']
  const pct = (part: number, whole: number) => (whole ? Math.round((1000 * part) / whole) / 10 : 0)
  const round = (v: number | null) => (v == null ? null : Math.round(Number(v) * 10) / 10)
  const h = head!
  return {
    sample: {
      items: h.items,
      firstPassMatchPct: pct(h.clean, h.invoiced),
      touchlessPct: pct(h.touchless, h.items),
      blockRatePct: pct(h.blocked, h.items),
      medianDaysBlocked: round(h.daysBlocked),
      medianDaysMatched: round(h.daysMatched),
    },
    byArea: await blockRate(db, s.items.spendArea, 100),
    byVendor: await blockRate(db, s.items.vendorName, 40),
    touchlessByFlow: touchlessByFlow.map((r) => ({ ...r, ratePct: pct(r.touchless, r.items) })),
    blockedWaits: waits
      .filter((w) => w.bucket != null)
      .map((w) => ({ name: labels[w.bucket]!, items: w.items })),
    fullData: (await getMeta(db)).fullData,
  }
}
