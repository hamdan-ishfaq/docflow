import {
  boolean,
  index,
  integer,
  jsonb,
  pgTable,
  primaryKey,
  real,
  serial,
  text,
  timestamp,
  uniqueIndex,
} from 'drizzle-orm/pg-core'

const time = (name: string) => timestamp(name, { withTimezone: true, mode: 'string' })

export const items = pgTable(
  'items',
  {
    caseId: text('case_id').primaryKey(),
    ebeln: text('ebeln').notNull(),
    ebelp: text('ebelp').notNull(),
    company: text('company').notNull(),
    vendor: text('vendor').notNull(),
    vendorName: text('vendor_name').notNull(),
    spendArea: text('spend_area').notNull(),
    month: text('month').notNull(),
    flow: text('flow').notNull(),
    status: text('status').notNull(),
    reasonCode: text('reason_code').notNull(),
    flagCodes: text('flag_codes').array().notNull(),
    isTouchless: boolean('is_touchless').notNull(),
    invoiceToClearDays: real('invoice_to_clear_days'),
    invoicedAt: time('invoiced_at'),
    blockedDays: real('blocked_days'),
    eventCount: integer('event_count').notNull(),
  },
  (t) => [
    index('items_status_idx').on(t.status),
    index('items_vendor_idx').on(t.vendor),
    index('items_area_idx').on(t.spendArea),
  ],
)

export const events = pgTable(
  'events',
  {
    eventId: integer('event_id').primaryKey(),
    caseId: text('case_id')
      .notNull()
      .references(() => items.caseId),
    seq: integer('seq').notNull(),
    ts: time('ts').notNull(),
    activity: text('activity').notNull(),
    eventClass: text('event_class').notNull(),
    tx: text('tx').notNull(),
    userId: text('user_id').notNull(),
    userKind: text('user_kind').notNull(),
    isSuspectTs: boolean('is_suspect_ts').notNull(),
  },
  (t) => [index('events_case_idx').on(t.caseId)],
)

/** Which events prove which reason or control flag. */
export const evidence = pgTable(
  'evidence',
  {
    caseId: text('case_id').notNull(),
    eventId: integer('event_id').notNull(),
    code: text('code').notNull(),
  },
  (t) => [primaryKey({ columns: [t.caseId, t.eventId, t.code] })],
)

export const itemFlags = pgTable(
  'item_flags',
  {
    caseId: text('case_id').notNull(),
    code: text('code').notNull(),
    kind: text('kind').notNull(),
  },
  (t) => [primaryKey({ columns: [t.caseId, t.code] })],
)

export const configAdvice = pgTable(
  'config_advice',
  {
    spendArea: text('spend_area').notNull(),
    flow: text('flow').notNull(),
    items: integer('items').notNull(),
    blockedItems: integer('blocked_items').notNull(),
    medianDaysBlocked: real('median_days_blocked'),
    paidBeforeGr: integer('paid_before_gr').notNull(),
    blockRatePct: real('block_rate_pct').notNull(),
    toleranceAdvice: text('tolerance_advice'),
    grIvAdvice: text('gr_iv_advice'),
  },
  (t) => [primaryKey({ columns: [t.spendArea, t.flow] })],
)

export const meta = pgTable('meta', {
  key: text('key').primaryKey(),
  value: jsonb('value').notNull(),
})

export const proposals = pgTable(
  'proposals',
  {
    id: serial('id').primaryKey(),
    visitorId: text('visitor_id').notNull(),
    caseId: text('case_id')
      .notNull()
      .references(() => items.caseId),
    action: text('action').notNull(),
    rationale: text('rationale').notNull(),
    eventIds: integer('event_ids').array().notNull(),
    source: text('source').notNull(),
    createdAt: time('created_at').notNull().defaultNow(),
  },
  (t) => [uniqueIndex('proposals_once_idx').on(t.visitorId, t.caseId, t.action)],
)

/** One decision per proposal, enforced by the database. */
export const decisions = pgTable(
  'decisions',
  {
    id: serial('id').primaryKey(),
    proposalId: integer('proposal_id')
      .notNull()
      .references(() => proposals.id),
    decision: text('decision').notNull(),
    idempotencyKey: text('idempotency_key').notNull(),
    decidedAt: time('decided_at').notNull().defaultNow(),
  },
  (t) => [
    uniqueIndex('decisions_proposal_idx').on(t.proposalId),
    uniqueIndex('decisions_key_idx').on(t.idempotencyKey),
  ],
)

/** One row per simulated run. The unique proposal id is what makes "at most once" true. */
export const actionRuns = pgTable(
  'action_runs',
  {
    id: serial('id').primaryKey(),
    proposalId: integer('proposal_id')
      .notNull()
      .references(() => proposals.id),
    result: text('result').notNull(),
    simulated: boolean('simulated').notNull().default(true),
    ranAt: time('ran_at').notNull().defaultNow(),
  },
  (t) => [uniqueIndex('action_runs_proposal_idx').on(t.proposalId)],
)

export const auditLog = pgTable('audit_log', {
  id: serial('id').primaryKey(),
  proposalId: integer('proposal_id')
    .notNull()
    .references(() => proposals.id),
  visitorId: text('visitor_id').notNull(),
  entry: text('entry').notNull(),
  at: time('at').notNull().defaultNow(),
})

export const answerCache = pgTable('answer_cache', {
  key: text('key').primaryKey(),
  value: jsonb('value').notNull(),
  createdAt: time('created_at').notNull().defaultNow(),
})

export const usageCounters = pgTable(
  'usage_counters',
  {
    bucket: text('bucket').notNull(),
    key: text('key').notNull(),
    count: integer('count').notNull(),
  },
  (t) => [primaryKey({ columns: [t.bucket, t.key] })],
)
