import { join } from 'node:path'
import { seedDb } from './seed'
import type { Db } from './types'

const migrationsFolder = () => join(process.cwd(), 'drizzle')

/** A new database with the schema applied and the sample loaded. */
export async function createDb(url = process.env.DATABASE_URL): Promise<Db> {
  let db: Db
  if (url) {
    const { drizzle } = await import('drizzle-orm/node-postgres')
    const { migrate } = await import('drizzle-orm/node-postgres/migrator')
    const real = drizzle(url)
    await migrate(real, { migrationsFolder: migrationsFolder() })
    db = real as unknown as Db
  } else {
    const { PGlite } = await import('@electric-sql/pglite')
    const { drizzle } = await import('drizzle-orm/pglite')
    const { migrate } = await import('drizzle-orm/pglite/migrator')
    const embedded = drizzle(new PGlite())
    await migrate(embedded, { migrationsFolder: migrationsFolder() })
    db = embedded as unknown as Db
  }
  await seedDb(db)
  return db
}

const store = globalThis as unknown as { docflowDb?: Promise<Db> }

/** One database per server process. A failed start is retried on the next request. */
export function getDb(): Promise<Db> {
  store.docflowDb ??= createDb().catch((error: unknown) => {
    store.docflowDb = undefined
    throw error
  })
  return store.docflowDb
}
