import { expect, test } from '@playwright/test'

/** The tool server in the built app, over real HTTP. The token is set in the config. */
const token = 'e2e-token-0123456789'
const call = {
  jsonrpc: '2.0',
  id: 1,
  method: 'tools/call',
  params: {
    name: 'explain_invoice_block',
    arguments: { supplier_number: 'vendorID_0000', purchase_order: '1' },
  },
}

test('the tool server needs the token and answers over MCP', async ({ request }) => {
  const headers = { accept: 'application/json, text/event-stream' }
  expect((await request.post('/api/mcp', { headers, data: call })).status()).toBe(401)
  const reply = await request.post('/api/mcp', {
    headers: { ...headers, authorization: `Bearer ${token}` },
    data: call,
  })
  expect(reply.status()).toBe(200)
  expect((await reply.json()).result).toMatchObject({ isError: true })
})
