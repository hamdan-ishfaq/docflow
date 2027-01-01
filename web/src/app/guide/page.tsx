import Link from 'next/link'
import { AgentPanel } from '@/components/AgentPanel'
import { Glossary } from '@/components/Glossary'
import { Proposals } from '@/components/Proposals'
import { Segments } from '@/components/Segments'
import { Timeline } from '@/components/Timeline'
import { ACTIONS, allowedActions } from '@/lib/actions'
import { days } from '@/lib/labels'
import { checkCitations } from '@/server/agent/citations'
import { explainItem } from '@/server/agent/rules'
import { createToolbox, type ToolContext } from '@/server/agent/tools'
import { getDb } from '@/server/db/client'
import { myProposals } from '@/server/page'
import { getItem } from '@/server/services/items'
import { getMeta } from '@/server/services/overview'

export const dynamic = 'force-dynamic'

const STEPS = ['Evidence', 'Why', 'Proposed fix', 'Approval']

export default async function Guide({
  searchParams,
}: {
  searchParams: Promise<{ step?: string }>
}) {
  const asked = Number((await searchParams).step)
  const step = Number.isInteger(asked) && asked >= 1 && asked <= STEPS.length ? asked : 1
  const db = await getDb()
  const { guidedCaseId } = await getMeta(db)
  const { item, events } = (await getItem(db, guidedCaseId))!
  const main = allowedActions(item.reasonCode)[0]!

  // Step 2 is the rule-based explanation: it costs no model request and writes nothing.
  let segments: ReturnType<typeof checkCitations>['segments'] = []
  if (step === 2) {
    const context: ToolContext = { db, visitorId: 'guide', source: 'rules' }
    const toolbox = createToolbox(context)
    const text = await explainItem(context, toolbox, guidedCaseId, () => {}, { propose: false })
    segments = checkCitations(text, toolbox.seen).segments
  }
  const proposals = step >= 3 ? await myProposals(guidedCaseId) : []

  return (
    <>
      <nav className="card !py-3" aria-label="Guided run steps">
        <ol className="grid grid-cols-2 gap-1 sm:grid-cols-4">
          {STEPS.map((label, i) => (
            <li key={label}>
              <Link
                href={`/guide?step=${i + 1}`}
                aria-current={step === i + 1 ? 'step' : undefined}
                className="flex min-h-11 items-center rounded-xl px-3 text-sm font-semibold hover:bg-row aria-[current=step]:bg-marker aria-[current=step]:text-[#1c1812]"
              >
                {i + 1}. {label}
              </Link>
            </li>
          ))}
        </ol>
      </nav>

      <section className="card flex flex-col gap-4" aria-labelledby="step-title">
        <p className="text-sm text-soft">
          Order line {item.ebeln} / {item.ebelp} · {item.vendorName} · {item.spendArea} · blocked for{' '}
          {days(item.blockedDays)}
        </p>
        {step === 1 && (
          <>
            <h1 id="step-title" className="text-2xl font-bold">
              What happened
            </h1>
            <p className="max-w-prose">
              Each line is one event from the log. The marked lines are the proof of the problem.
              A goods receipt is the record that the goods arrived.
            </p>
            <Timeline events={events} />
            <Glossary />
          </>
        )}
        {step === 2 && (
          <>
            <h1 id="step-title" className="text-2xl font-bold">
              Why it was blocked
            </h1>
            <p className="max-w-prose">
              A payment block is a stop mark: a blocked invoice is not paid. The codes after a
              sentence are the events that prove it.
            </p>
            <Segments segments={segments} />
            <details>
              <summary className="cursor-pointer py-2 font-semibold">Show the events</summary>
              <Timeline events={events} />
            </details>
          </>
        )}
        {step === 3 && (
          <>
            <h1 id="step-title" className="text-2xl font-bold">
              {ACTIONS[main].label}
            </h1>
            <p className="max-w-prose">
              {ACTIONS[main].detail} “Release” means removing the block. You decide; nothing happens
              by itself.
            </p>
            <ul className="list-disc pl-5">
              <li>Is there a goods receipt? The log shows one.</li>
              <li>Are the price and quantity right? The log does not say. Check the invoice.</li>
              <li>Is the same problem common? Look at the supplier and spend area first.</li>
            </ul>
            <Proposals
              key={proposals.map((p) => p.id).join()}
              caseId={guidedCaseId}
              actions={[main]}
              initial={proposals.filter((p) => p.action === main)}
            />
            <p className="text-sm text-soft">
              A proposal changes nothing. It runs only after you approve it, and only as a simulation.
            </p>
          </>
        )}
        {step === 4 && (
          <>
            <h1 id="step-title" className="text-2xl font-bold">
              Approve or reject
            </h1>
            <p className="max-w-prose">
              A person must agree before anything runs. It can run only once, and every decision is
              written down.
            </p>
            <Proposals
              key={proposals.map((p) => p.id).join()}
              caseId={guidedCaseId}
              actions={proposals.length ? [] : [main]}
              initial={proposals}
            />
            <p>
              Done? <Link href="/queue" className="link">See the other blocked invoices</Link> or{' '}
              <Link href={`/items/${guidedCaseId}`} className="link">open this item</Link>.
            </p>
          </>
        )}
        <div className="flex justify-between gap-2">
          {step > 1 ? (
            <Link href={`/guide?step=${step - 1}`} className="btn">
              Back
            </Link>
          ) : (
            <Link href="/" className="btn">
              Start page
            </Link>
          )}
          {step < STEPS.length && (
            <Link href={`/guide?step=${step + 1}`} className="btn btn-main">
              Next: {STEPS[step]!.toLowerCase()}
            </Link>
          )}
        </div>
      </section>

      {step === 2 && (
        <AgentPanel
          caseId={guidedCaseId}
          title="Ask about this item"
          suggestions={['Why was this invoice blocked?', 'Is this common for this supplier?']}
        />
      )}
    </>
  )
}
