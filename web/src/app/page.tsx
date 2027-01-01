import Link from 'next/link'
import { WarmUp } from '@/components/WarmUp'
import { date, days, stage } from '@/lib/labels'
import { getDb } from '@/server/db/client'
import { getItem } from '@/server/services/items'
import { getMeta } from '@/server/services/overview'

// Same for every visitor, so it is built once and opens at once.
export const dynamic = 'force-static'

export default async function Start() {
  const db = await getDb()
  const { guidedCaseId } = await getMeta(db)
  const { item, events } = (await getItem(db, guidedCaseId))!
  const steps = events.filter((e) =>
    ['po_create', 'gr', 'ir', 'block_release', 'clear'].includes(e.eventClass),
  )

  return (
    <>
      <WarmUp />
      <section className="card grid gap-6 lg:grid-cols-[3fr_2fr]" aria-labelledby="start-title">
        <div className="flex flex-col items-start gap-4">
          <p className="chip chip-fault">Blocked invoice</p>
          <h1 id="start-title" className="text-3xl font-bold tracking-tight text-balance sm:text-5xl">
            This invoice could not be paid for {days(item.blockedDays)}.
          </h1>
          <p className="max-w-prose text-lg">
            A supplier sent a bill. SAP, the company’s business software, put a stop on it. DocFlow
            shows what happened, with the events that prove it, and what to do next.
          </p>
          <Link href="/guide" className="btn btn-main text-lg">
            See what happened
          </Link>
          <p className="text-sm text-soft">
            A real case from a public, anonymised log. It is shown as it happened; the block was
            removed later. About one minute, no account needed.
          </p>
        </div>
        <div className="flex flex-col gap-3">
          <dl className="rounded-2xl bg-row px-4 py-1">
            {[
              ['Order line', `${item.ebeln} / ${item.ebelp}`],
              ['Supplier', item.vendorName],
              ['Spend area', item.spendArea],
              ['Invoice entered', item.invoicedAt ? date(item.invoicedAt) : '–'],
              ['Waited', days(item.blockedDays)],
            ].map(([term, value]) => (
              <div key={term} className="flex justify-between gap-4 border-line py-2 not-first:border-t">
                <dt className="font-semibold">{term}</dt>
                <dd className="text-right">{value}</dd>
              </div>
            ))}
          </dl>
          <ol className="flex flex-wrap gap-2 text-sm" aria-label="What happened">
            {steps.map((e) => (
              <li
                key={e.eventId}
                className={`event !py-1.5 ${e.proves.length ? 'event-proof' : 'bg-row'}`}
              >
                <span className="block font-semibold">{stage(e.eventClass)}</span>
                <span className="text-soft">{date(e.ts)}</span>
              </li>
            ))}
          </ol>
        </div>
      </section>
      <div className="grid gap-4 sm:grid-cols-2">
        <section className="card">
          <h2 className="text-lg font-bold">Work queue</h2>
          <p>All order lines with a problem. Search, filter, and open one.</p>
          <Link href="/queue" className="btn mt-3">
            Open the work queue
          </Link>
        </section>
        <section className="card">
          <h2 className="text-lg font-bold">Overview</h2>
          <p>Where invoices get blocked most, and how long payment takes.</p>
          <Link href="/overview" className="btn mt-3">
            Open the overview
          </Link>
        </section>
      </div>
    </>
  )
}
