import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { gunzipSync } from 'node:zlib'
import { eq, sql } from 'drizzle-orm'
import { z } from 'zod'
import type { Db } from './types'
import * as s from './schema'

const table = z.object({ columns: z.array(z.string()), rows: z.array(z.array(z.unknown())) })

const fullData = z.object({
  source: z.string(),
  items: z.number(),
  firstPassMatchPct: z.number(),
  touchlessPct: z.number(),
  medianDaysToClear: z.number(),
  medianDaysBlocked: z.number(),
  medianDaysMatched: z.number(),
  reasons: z.array(
    z.object({ status: z.string(), reason: z.string(), items: z.number(), sharePct: z.number() }),
  ),
})

const seedFile = z.object({
  items: table,
  events: table,
  evidence: table,
  flags: table,
  advice: table,
  guidedCaseId: z.string(),
  fullData,
})

export type FullData = z.infer<typeof fullData>
export type Seed = z.infer<typeof seedFile>

export function readSeed(): Seed {
  const packed = readFileSync(join(process.cwd(), 'seed', 'seed.json.gz'))
  return seedFile.parse(JSON.parse(gunzipSync(packed).toString('utf8')))
}

/** Turn a column/row table into objects, renaming snake_case columns to camelCase. */
function objects(t: z.infer<typeof table>, rename: Record<string, string> = {}) {
  const keys = t.columns.map(
    (c) => rename[c] ?? c.replace(/_(\w)/g, (_, x: string) => x.toUpperCase()),
  )
  return t.rows.map((row) => Object.fromEntries(keys.map((k, i) => [k, row[i]])))
}

function chunks<T>(rows: T[], size = 1000): T[][] {
  return Array.from({ length: Math.ceil(rows.length / size) }, (_, i) =>
    rows.slice(i * size, (i + 1) * size),
  )
}

/** Load the seed once. Safe to call on every start and from several processes. */
export async function seedDb(db: Db, load: () => Seed = readSeed): Promise<boolean> {
  return db.transaction(async (tx) => {
    await tx.execute(sql`select pg_advisory_xact_lock(hashtext('docflow-seed'))`)
    const done = await tx.select().from(s.meta).where(eq(s.meta.key, 'guidedCaseId'))
    if (done.length > 0) return false
    const seed = load()
    const insert = async (target: Parameters<typeof tx.insert>[0], rows: object[]) => {
      for (const part of chunks(rows)) await tx.insert(target).values(part as never)
    }
    await insert(s.items, objects(seed.items))
    await insert(
      s.events,
      objects(seed.events, { event_seq: 'seq', is_suspect_ts: 'isSuspectTs' }),
    )
    await insert(s.evidence, objects(seed.evidence))
    await insert(s.itemFlags, objects(seed.flags))
    await insert(s.configAdvice, objects(seed.advice))
    await tx.insert(s.meta).values([
      { key: 'guidedCaseId', value: seed.guidedCaseId },
      { key: 'fullData', value: seed.fullData },
    ])
    return true
  })
}
