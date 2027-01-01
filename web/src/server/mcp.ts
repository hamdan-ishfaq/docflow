/**
 * DocFlow as a tool server (Model Context Protocol, streamable HTTP), so a support
 * inbox can look up why a supplier's invoice is not paid. Read only.
 *
 * The bearer token proves who is calling (the inbox), not which supplier wrote to
 * it. The supplier number and the order must belong together, which is a check for
 * mistakes and not a login.
 */
import { createHash, timingSafeEqual } from 'node:crypto'
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'
import { WebStandardStreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/webStandardStreamableHttp.js'
import { z } from 'zod'
import type { Db } from './db/types'
import { addressHash, json, sameOrigin } from './http'
import { take } from './services/limits'
import { explainInvoiceBlock, lookupPurchaseOrder } from './services/supplier'

export const MIN_TOKEN = 16
export const PER_MINUTE = 120

const NOT_FOUND = 'There is no such purchase order (or item) for that supplier number.'

const order = {
  supplier_number: z
    .string()
    .trim()
    .min(1)
    .max(40)
    .describe('The supplier number of the sender, such as vendorID_0136.'),
  purchase_order: z
    .string()
    .trim()
    .regex(/^\d{1,12}$/)
    .describe('The purchase order number, digits only.'),
}

/** A not-found answer is an error, so a caller does not count it as a confirmed look-up. */
const answer = (found: object | null) =>
  found
    ? { content: [{ type: 'text' as const, text: JSON.stringify(found) }] }
    : { content: [{ type: 'text' as const, text: NOT_FOUND }], isError: true }

function server(db: Db) {
  const mcp = new McpServer({ name: 'DocFlow', version: '1.0.0' })
  const annotations = { readOnlyHint: true, openWorldHint: false }
  mcp.registerTool(
    'lookup_purchase_order',
    {
      description:
        "The items of one of a supplier's purchase orders and whether each was paid. Needs the supplier number and the order number.",
      inputSchema: order,
      annotations,
    },
    async (a) => answer(await lookupPurchaseOrder(db, a.supplier_number, a.purchase_order)),
  )
  mcp.registerTool(
    'explain_invoice_block',
    {
      description:
        'Why an invoice on a purchase order is or is not paid: payment block, goods receipt, invoice and payment dates, with the events that prove them. Use it for "why have I not been paid?".',
      inputSchema: {
        ...order,
        item: z
          .string()
          .trim()
          .regex(/^\d{1,5}$/)
          .optional()
          .describe('The order item number. Left out: the blocked or unpaid item.'),
      },
      annotations,
    },
    async (a) =>
      answer(await explainInvoiceBlock(db, a.supplier_number, a.purchase_order, a.item)),
  )
  return mcp
}

const digest = (value: string) => createHash('sha256').update(value).digest()

function authorised(request: Request, token: string): boolean {
  const [kind, given = ''] = (request.headers.get('authorization') ?? '').split(' ')
  return kind?.toLowerCase() === 'bearer' && timingSafeEqual(digest(given), digest(token))
}

/** Off (404) unless a token of at least 16 characters is set. */
export async function handleMcp(
  request: Request,
  openDb: () => Promise<Db>,
  token = process.env.DOCFLOW_MCP_TOKEN ?? '',
): Promise<Response> {
  if (token.length < MIN_TOKEN) return json({ error: 'Not found.' }, 404)
  if (!sameOrigin(request)) return json({ error: 'Not allowed.' }, 403)
  const db = await openDb()
  // Counted before the token check, so guessing the token is limited too.
  const minute = new Date().toISOString().slice(0, 16)
  if (!(await take(db, `mcp:${minute}`, addressHash(request), PER_MINUTE)))
    return json({ error: 'Too many requests. Wait one minute.' }, 429)
  if (!authorised(request, token))
    return new Response(JSON.stringify({ error: 'A valid token is required.' }), {
      status: 401,
      headers: { 'content-type': 'application/json', 'www-authenticate': 'Bearer' },
    })
  // Stateless: no session and no stream, so any server instance can answer.
  if (request.method !== 'POST')
    return new Response(null, { status: 405, headers: { allow: 'POST' } })
  const transport = new WebStandardStreamableHTTPServerTransport({
    sessionIdGenerator: undefined,
    enableJsonResponse: true,
  })
  await server(db).connect(transport)
  return transport.handleRequest(request)
}
