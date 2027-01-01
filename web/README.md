# DocFlow web app

A work tool for an accounts-payable lead: which invoices had a problem, why, the
events that prove it, and what to do next. Next.js, TypeScript, Drizzle and
PostgreSQL.

```bash
cd web
npm ci
npm run dev        # http://localhost:3000, no account or database needed
```

Without settings it runs on PGlite (embedded Postgres, in memory) and the
assistant answers by rules. See [.env.example](.env.example) for a real database
and a Groq model.

## Checks

```bash
npm run lint && npm run typecheck && npm test
npm run build && npm run test:e2e   # once: npx playwright install chromium
```

Set `CHROMIUM_PATH` to use a browser that is already installed.

## Data

`seed/seed.json.gz` is the 5,000-item sample with its events, flags, evidence and
config advice, plus the published full-data KPIs read from `eval/results/rules.md`.
Rebuild it from the repository root after loading the sample and running dbt (see
`.github/workflows/ci.yml`):

```bash
uv run python -m docflow.webexport
uv run python -m docflow.webexport --check   # fails if the committed file is stale
```

CI runs the check after its dbt build, so a changed rule or model cannot leave
the web app and its tool server answering from old results. The dbt tests do not
catch this: with one payment event removed from the sample all of them still
pass, and the check fails.

A database is seeded only while it is empty. After a new export, drop its tables.
Derived from BPI Challenge 2019 (CC BY 4.0, B.F. van Dongen, 4TU.ResearchData).

## The assistant

- Tools are typed (zod). Every step is streamed to the screen.
- The model never writes a sentence that is shown. Tools return numbered facts,
  written by code from the data, and the model chooses which ones answer the
  question. An earlier version let it write freely with citations. In a live
  test it cited real events for two false claims, so citations were not enough.
- It can only propose. A person approves or rejects, once. Unique constraints on
  the proposal and the idempotency key enforce that, and each step is logged.
- Actions are **simulated**. No SAP system is connected.
- At most 5 model requests per question, daily limits per visitor and in total,
  and saved answers per item. Without a key, or past a limit, rules answer.

There is no login. A cookie gives each visitor their own proposals and history.

## Tool server (MCP)

`/api/mcp` is a streamable HTTP MCP server with two read-only tools,
`lookup_purchase_order` and `explain_invoice_block`. It is off until
`DOCFLOW_MCP_TOKEN` is set. It is a route in this app, not a second service, so
it uses the same data, services and rate limit counter. Setup, and what it does
and does not check about the caller: [Connect to NEXUS](../README.md#connect-to-nexus).

## Deploy on Vercel

Set the root directory to `web/`. Set `DATABASE_URL`: the embedded database
lives in one server instance's memory, so on serverless hosting a proposal made
on one instance can be missing on the next. Run `npm run db:seed` once with that
URL before the first visit.
