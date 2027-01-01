import { cookies } from 'next/headers'
import { VISITOR_COOKIE } from './http'
import { getDb } from './db/client'
import { listProposals } from './services/approvals'

/** This visitor's proposals for one item; none for a first visit. */
export async function myProposals(caseId: string) {
  const id = (await cookies()).get(VISITOR_COOKIE)?.value
  return id ? listProposals(await getDb(), id, caseId) : []
}
