import { sql } from 'drizzle-orm'
import * as s from '../db/schema'
import type { Db } from '../db/types'

/** Count one use. Returns false, without counting, once the limit is reached. */
export async function take(db: Db, bucket: string, key: string, limit: number): Promise<boolean> {
  if (limit < 1) return false
  const rows = await db
    .insert(s.usageCounters)
    .values({ bucket, key, count: 1 })
    .onConflictDoUpdate({
      target: [s.usageCounters.bucket, s.usageCounters.key],
      set: { count: sql`${s.usageCounters.count} + 1` },
      setWhere: sql`${s.usageCounters.count} < ${limit}`,
    })
    .returning({ count: s.usageCounters.count })
  return rows.length > 0
}
