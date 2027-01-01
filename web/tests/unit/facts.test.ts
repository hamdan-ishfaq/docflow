import { expect, it } from 'vitest'
import { itemFacts } from '@/server/agent/facts'
import { getItem } from '@/server/services/items'
import * as s from '@/server/db/schema'
import { testDb } from './helpers'

it('every dated fact agrees with the events, for 400 items', async () => {
  const db = await testDb()
  const cases = await db.select({ id: s.items.caseId }).from(s.items).orderBy(s.items.caseId).limit(400)
  let ordered = 0
  for (const { id } of cases) {
    const detail = (await getItem(db, id))!
    const facts = itemFacts(detail)
    const own = new Set(detail.events.map((e) => e.eventId))
    expect(facts.flatMap((f) => f.eventIds ?? []).every((e) => own.has(e))).toBe(true)
    const order = facts.find((f) => f.kind === 'order')
    if (!order) continue
    ordered += 1
    const at = (...classes: string[]) =>
      Math.min(...detail.events.filter((e) => classes.includes(e.eventClass)).map((e) => Date.parse(e.ts)))
    expect(order.text.startsWith('The goods receipt came before')).toBe(at('gr') < at('ir', 'subsequent_ir'))
  }
  expect(ordered).toBeGreaterThan(50)
})
