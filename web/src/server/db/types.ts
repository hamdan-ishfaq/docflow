import type { PgDatabase, PgQueryResultHKT } from 'drizzle-orm/pg-core'

/** What services need. Both the PGlite and the node-postgres drivers satisfy it. */
export type Db = PgDatabase<PgQueryResultHKT, Record<string, unknown>>
