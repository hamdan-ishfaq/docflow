// Apply migrations and load the sample into DATABASE_URL: npm run db:seed
import { createDb } from '../src/server/db/client'

if (!process.env.DATABASE_URL) {
  console.error('Set DATABASE_URL. Without it the app seeds its own embedded database.')
  process.exit(1)
}
await createDb()
console.log('Database is ready.')
process.exit(0)
