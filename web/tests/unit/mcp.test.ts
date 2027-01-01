import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import { beforeAll, describe, expect, it } from 'vitest'
import * as s from '@/server/db/schema'
import type { Db } from '@/server/db/types'
import { handleMcp, PER_MINUTE } from '@/server/mcp'
import { explainInvoiceBlock, lookupPurchaseOrder, MAX_ANSWER } from '@/server/services/supplier'
import { testDb } from './helpers'

const TOKEN = 'test-token-0123456789'
const URL_ = 'http://localhost/api/mcp'
let db: Db
let items: (typeof s.items.$inferSelect)[]
beforeAll(async () => {
  db = await testDb()
  items = await db.select().from(s.items)
})

const handle = (request: Request, token = TOKEN) => handleMcp(request, async () => db, token)
const post = (headers: Record<string, string> = {}) =>
  new Request(URL_, { method: 'POST', headers, body: '{}' })

/** A real MCP client, with the network replaced by the request handler. */
async function connect() {
  const client = new Client({ name: 'test', version: '1' })
  await client.connect(
    new StreamableHTTPClientTransport(new URL(URL_), {
      requestInit: { headers: { authorization: `Bearer ${TOKEN}` } },
      fetch: (url, init) => handle(new Request(url, init)),
    }),
  )
  return client
}

const text = (result: Awaited<ReturnType<Client['callTool']>>) =>
  (result.content as { text: string }[])[0]!.text

describe('access', () => {
  it('is off without a token of 16 characters', async () => {
    for (const token of ['', 'short']) {
      const reply = await handleMcp(post(), () => Promise.reject(new Error('no db')), token)
      expect(reply.status).toBe(404)
    }
  })

  it('refuses a missing or wrong token and another web page', async () => {
    expect((await handle(post())).status).toBe(401)
    expect((await handle(post({ authorization: 'Bearer wrong-token-0123456' }))).status).toBe(401)
    expect((await handle(post({ authorization: `Basic ${TOKEN}` }))).status).toBe(401)
    const other = post({ authorization: `Bearer ${TOKEN}`, origin: 'https://evil.example' })
    expect((await handle(other)).status).toBe(403)
  })

  it('limits one address per minute, wrong tokens included', async () => {
    const from = { 'x-forwarded-for': '203.0.113.9' }
    const codes = []
    // Two minutes' worth: at least one minute's limit is passed, whatever the clock does.
    for (let i = 0; i <= PER_MINUTE * 2; i++) codes.push((await handle(post(from))).status)
    expect(codes[0]).toBe(401)
    expect(codes).toContain(429)
  })
})

describe('tools over MCP', () => {
  it('offers two read-only look-ups and no search or action', async () => {
    const { tools } = await (await connect()).listTools()
    expect(tools.map((t) => t.name).sort()).toEqual([
      'explain_invoice_block',
      'lookup_purchase_order',
    ])
    expect(tools.every((t) => t.annotations?.readOnlyHint)).toBe(true)
  })

  it('explains an unpaid invoice with the events that prove it', async () => {
    const open = items.find((i) => i.caseId === '4508076346_00010')!
    const result = await (
      await connect()
    ).callTool({
      name: 'explain_invoice_block',
      arguments: { supplier_number: open.vendor, purchase_order: open.ebeln, item: '10' },
    })
    const found = JSON.parse(text(result))
    expect(result.isError).toBeFalsy()
    expect(found).toMatchObject({ purchase_order: open.ebeln, item: open.ebelp })
    expect(found.payment).not.toBe('paid')
    const own = new Set((await db.select().from(s.events)).filter((e) => e.caseId === open.caseId).map((e) => e.eventId))
    expect(found.evidence.length).toBeGreaterThan(0)
    expect(found.evidence.every((e: { event_id: number }) => own.has(e.event_id))).toBe(true)
  })

  it("answers another supplier's order exactly like an unknown one", async () => {
    const item = items[0]!
    const other = items.find((i) => i.vendor !== item.vendor)!
    const client = await connect()
    for (const name of ['lookup_purchase_order', 'explain_invoice_block']) {
      const wrong = await client.callTool({
        name,
        arguments: { supplier_number: other.vendor, purchase_order: item.ebeln },
      })
      const unknown = await client.callTool({
        name,
        arguments: { supplier_number: other.vendor, purchase_order: '999999999999' },
      })
      expect(wrong.isError).toBe(true)
      expect(wrong).toEqual(unknown)
    }
  })

  it('rejects input that is not an order number', async () => {
    const result = await (
      await connect()
    ).callTool({
      name: 'lookup_purchase_order',
      arguments: { supplier_number: 'vendorID_0136', purchase_order: "1' or '1'='1" },
    })
    expect(result.isError).toBe(true)
  })
})

describe('what a supplier is told', () => {
  it('says blocked only when no later removal exists', async () => {
    const events = await db.select().from(s.events)
    const blocked = events.filter((e) => e.eventClass === 'block_set')
    let standing = 0
    for (const event of blocked) {
      const item = items.find((i) => i.caseId === event.caseId)!
      const found = (await explainInvoiceBlock(db, item.vendor, item.ebeln, item.ebelp))!
      if (found.payment !== 'blocked') continue
      standing++
      expect(found.facts[0]).toMatch(/^Not paid: a payment block was set on/)
      expect(
        events.some((e) => e.caseId === item.caseId && e.eventClass === 'clear'),
      ).toBe(false)
    }
    expect(standing).toBeGreaterThan(0)
  })

  it('stays under the size limit and holds no internal matters, for every order', async () => {
    const orders = [...new Map(items.map((i) => [i.ebeln, i])).values()]
    const users = /"user|batch_\d|user_\d|ordered and (received|entered)|after the invoice was|Possible next step/i
    let longest = 0
    for (const item of orders) {
      for (const found of [
        await lookupPurchaseOrder(db, item.vendor, item.ebeln),
        await explainInvoiceBlock(db, item.vendor, item.ebeln),
      ]) {
        const answer = JSON.stringify(found)
        longest = Math.max(longest, answer.length)
        expect(answer).not.toMatch(users)
        expect(answer).not.toContain('vendor_')
      }
    }
    expect(orders.length).toBeGreaterThan(4000)
    expect(longest).toBeLessThan(MAX_ANSWER)
  }, 180_000)
})

describe('invoices and payments that do not match up', () => {
  it('does not call an item paid when an invoice has no payment', async () => {
    const events = await db.select().from(s.events)
    const of = (caseId: string, ...classes: string[]) =>
      events.filter((e) => e.caseId === caseId && classes.includes(e.eventClass)).length
    const short = items.find((i) => {
      const paid = of(i.caseId, 'clear')
      return i.status !== 'CLOSED' && paid > 0 && of(i.caseId, 'ir', 'subsequent_ir') > paid
    })!
    const found = (await explainInvoiceBlock(db, short.vendor, short.ebeln, short.ebelp))!
    expect(found.payment).not.toBe('paid')
  })
})
