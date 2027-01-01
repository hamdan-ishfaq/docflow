import { Bars } from '@/components/Bars'
import { count } from '@/lib/labels'
import { getDb } from '@/server/db/client'
import { getOverview } from '@/server/services/overview'

// Same for every visitor, so it is built once and opens at once.
export const dynamic = 'force-static'

function Tiles({ tiles }: { tiles: [string, string, string][] }) {
  return (
    <dl className="grid grid-cols-2 gap-2 lg:grid-cols-4">
      {tiles.map(([label, value, help]) => (
        <div key={label} className="rounded-2xl bg-row p-3">
          <dt className="text-sm font-semibold">{label}</dt>
          <dd className="text-3xl font-bold tracking-tight">{value}</dd>
          <dd className="text-xs text-soft">{help}</dd>
        </div>
      ))}
    </dl>
  )
}

const HELP = {
  match: 'Invoiced lines with no problem',
  touch: 'Lines no person had to change, block or release',
  blocked: 'Median days from invoice to payment',
  matched: 'Median days from invoice to payment',
}

export default async function Overview() {
  const { sample, byArea, byVendor, touchlessByFlow, blockedWaits, fullData } = await getOverview(
    await getDb(),
  )
  const rate = (r: { name: string; ratePct: number; items: number }) => ({
    name: r.name,
    value: r.ratePct,
    label: `${r.ratePct}%`,
    note: `of ${count(r.items)} lines`,
  })

  return (
    <>
      <section className="card flex flex-col gap-3" aria-labelledby="full-title">
        <h1 id="full-title" className="text-2xl font-bold">
          Overview
        </h1>
        <h2 className="font-bold">Full data: {count(fullData.items)} order lines</h2>
        <Tiles
          tiles={[
            ['Match first time', `${fullData.firstPassMatchPct}%`, HELP.match],
            ['Touchless', `${fullData.touchlessPct}%`, HELP.touch],
            ['Days to pay, blocked', String(fullData.medianDaysBlocked), HELP.blocked],
            ['Days to pay, matched', String(fullData.medianDaysMatched), HELP.matched],
          ]}
        />
        <p className="text-sm text-soft">
          Published results, from {fullData.source}. The longer wait of blocked invoices is a link
          in the data, not proof that the block alone causes it.
        </p>
      </section>
      <section className="card flex flex-col gap-3" aria-labelledby="sample-title">
        <h2 id="sample-title" className="font-bold">
          Sample: {count(sample.items)} order lines (what this app holds)
        </h2>
        <Tiles
          tiles={[
            ['Match first time', `${sample.firstPassMatchPct}%`, HELP.match],
            ['Touchless', `${sample.touchlessPct}%`, HELP.touch],
            ['Days to pay, blocked', String(sample.medianDaysBlocked), HELP.blocked],
            ['Days to pay, matched', String(sample.medianDaysMatched), HELP.matched],
          ]}
        />
        <p className="text-sm text-soft">
          The sample holds extra lines of the rarer order types, so its numbers differ from the full
          data. All charts below use the sample.
        </p>
      </section>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <section className="card">
          <h2 className="font-bold">Blocked share by spend area</h2>
          <p className="mb-2 text-sm text-soft">Areas with 100 lines or more. Highest 8.</p>
          <Bars caption="Blocked share by spend area, sample" nameHeading="Spend area" valueHeading="Blocked share" rows={byArea.map(rate)} />
        </section>
        <section className="card">
          <h2 className="font-bold">Blocked share by supplier</h2>
          <p className="mb-2 text-sm text-soft">Suppliers with 40 lines or more. Highest 8.</p>
          <Bars caption="Blocked share by supplier, sample" nameHeading="Supplier" valueHeading="Blocked share" rows={byVendor.map(rate)} />
        </section>
        <section className="card">
          <h2 className="font-bold">Touchless share by order type</h2>
          <p className="mb-2 text-sm text-soft">
            “GR” means goods receipt: the record that goods arrived. In this sample, every 2-way
            match line had a change approval by a person, so none is touchless.
          </p>
          <Bars caption="Touchless share by order type, sample" nameHeading="Order type" valueHeading="Touchless share" rows={touchlessByFlow.map(rate)} />
        </section>
        <section className="card">
          <h2 className="font-bold">How long blocked invoices took to be paid</h2>
          <p className="mb-2 text-sm text-soft">Number of blocked lines, by days from invoice to payment.</p>
          <Bars
            caption="Days to pay for blocked invoices, sample"
            nameHeading="Days to pay"
            valueHeading="Lines"
            rows={blockedWaits.map((w) => ({ name: w.name, value: w.items, label: count(w.items) }))}
          />
        </section>
      </div>
    </>
  )
}
