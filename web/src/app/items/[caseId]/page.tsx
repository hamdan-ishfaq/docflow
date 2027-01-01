import Link from 'next/link'
import { notFound } from 'next/navigation'
import { AgentPanel } from '@/components/AgentPanel'
import { Glossary } from '@/components/Glossary'
import { Proposals } from '@/components/Proposals'
import { Timeline } from '@/components/Timeline'
import { allowedActions } from '@/lib/actions'
import { days, flagLabel, REASONS, reasonShort, STATUSES } from '@/lib/labels'
import { getDb } from '@/server/db/client'
import { myProposals } from '@/server/page'
import { caseIdSchema, getItem } from '@/server/services/items'

export const dynamic = 'force-dynamic'

export default async function Item({ params }: { params: Promise<{ caseId: string }> }) {
  const id = caseIdSchema.safeParse((await params).caseId)
  if (!id.success) notFound()
  const detail = await getItem(await getDb(), id.data)
  if (!detail) notFound()
  const { item, events } = detail
  const actions = allowedActions(item.reasonCode)
  const proposals = await myProposals(item.caseId)
  const otherFlags = item.flagCodes.filter((c) => c !== item.reasonCode)

  return (
    <>
      <section className="card flex flex-col items-start gap-3" aria-labelledby="item-title">
        <Link href="/queue" className="link text-sm">
          Back to the work queue
        </Link>
        <p className={`chip ${item.status === 'EXCEPTION' ? 'chip-fault' : ''}`}>
          {STATUSES[item.status]}
        </p>
        <h1 id="item-title" className="text-2xl font-bold sm:text-3xl">
          {reasonShort(item.reasonCode)}
        </h1>
        <p className="max-w-prose">{REASONS[item.reasonCode]?.plain}</p>
        <p className="text-soft">
          Order line {item.ebeln} / {item.ebelp} · {item.vendorName} · {item.spendArea} · {item.flow}
          {item.blockedDays !== null && ` · blocked for ${days(item.blockedDays)}`}
        </p>
        {otherFlags.length > 0 && (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            Also check:
            {otherFlags.map((code) => (
              <span key={code} className="chip chip-fault">
                {flagLabel(code)}
              </span>
            ))}
          </p>
        )}
      </section>
      <div className="grid items-start gap-4 lg:grid-cols-[3fr_2fr]">
        <section className="card flex flex-col gap-3" aria-labelledby="events-title">
          <h2 id="events-title" className="text-lg font-bold">
            Event history
          </h2>
          <Timeline events={events} />
          <Glossary />
        </section>
        <div className="flex min-w-0 flex-col gap-4">
          {(actions.length > 0 || proposals.length > 0) && (
            <section className="card flex flex-col gap-3" aria-labelledby="actions-title">
              <h2 id="actions-title" className="text-lg font-bold">
                What to do
              </h2>
              <Proposals
                key={proposals.map((p) => p.id).join()}
                caseId={item.caseId}
                actions={actions}
                initial={proposals}
              />
            </section>
          )}
          <AgentPanel
            key={item.caseId}
            caseId={item.caseId}
            title="Ask about this item"
            suggestions={['What is wrong here?', 'What should I do next?']}
          />
        </div>
      </div>
    </>
  )
}
