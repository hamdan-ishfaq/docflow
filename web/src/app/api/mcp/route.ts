import { getDb } from '@/server/db/client'
import { handleMcp } from '@/server/mcp'

const handle = (request: Request) => handleMcp(request, getDb)

export { handle as DELETE, handle as GET, handle as POST }
