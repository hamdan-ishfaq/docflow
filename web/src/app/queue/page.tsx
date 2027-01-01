import Link from 'next/link'
import { AgentPanel } from '@/components/AgentPanel'
import { count, date, days, flagLabel, reasonShort, STATUSES } from '@/lib/labels'
import { getDb } from '@/server/db/client'
import { filterOptions, listQueue, queueSchema, type QueueQuery } from '@/server/services/items'

export const dynamic = 'force-dynamic'

/** The filters that differ from the default, as URL parameters. */
function params(query: QueueQuery, page = query.page): Record<string, string> {
  const defaults = queueSchema.parse({})
  return Object.fromEntries(
    Object.entries({ ...query, page })
      .filter(([k, v]) => v !== undefined && v !== '' && v !== defaults[k as keyof QueueQuery])
      .map(([k, v]) => [k, String(v)]),
  )
}

function Select({
  name,
  label,
  value,
  options,
}: {
  name: string
  label: string
  value: string | undefined
  options: [string, string][]
}) {
  return (
    <label className="flex flex-col gap-1 text-sm font-semibold">
      {label}
      <select name={name} defaultValue={value ?? ''} className="field font-normal">
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  )
}

export default async function Queue({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>
}) {
  const query = queueSchema.parse(await searchParams)
  const db = await getDb()
  const [{ rows, total, page, pages }, options] = await Promise.all([
    listQueue(db, query),
    filterOptions(db),
  ])
  const any = (label: string, list: string[], name: (v: string) => string): [string, string][] => [
    ['', label],
    ...list.map((v): [string, string] => [v, name(v)]),
  ]
  const asIs = (v: string) => v

  return (
    <>
      <section className="card flex flex-col gap-4" aria-labelledby="queue-title">
        <div>
          <h1 id="queue-title" className="text-2xl font-bold">
            Work queue
          </h1>
          <p className="text-soft">
            Order lines from a 5,000-line sample. It starts with the problems, longest wait first.
          </p>
        </div>
        <form
          key={JSON.stringify(query)}
          action="/queue"
          className="grid grid-cols-2 gap-3 lg:grid-cols-4"
          role="search"
        >
          <label className="col-span-2 flex flex-col gap-1 text-sm font-semibold">
            Search order number or supplier
            <input name="q" type="search" maxLength={60} defaultValue={query.q} className="field font-normal" />
          </label>
          <Select
            name="status"
            label="Status"
            value={query.status}
            options={[...Object.entries(STATUSES), ['ALL', 'All']]}
          />
          <Select name="reason" label="Reason" value={query.reason} options={any('Any reason', options.reasons, reasonShort)} />
          <Select name="flag" label="Warning" value={query.flag} options={any('Any warning', options.flags, flagLabel)} />
          <Select name="vendor" label="Supplier" value={query.vendor} options={any('Any supplier', options.vendors, asIs)} />
          <Select name="area" label="Spend area" value={query.area} options={any('Any area', options.areas, asIs)} />
          <Select
            name="sort"
            label="Sort by"
            value={query.sort}
            options={[
              ['waited', 'Days blocked'],
              ['invoiced', 'Invoice date'],
              ['vendor', 'Supplier'],
              ['order', 'Order number'],
            ]}
          />
          <Select
            name="dir"
            label="Direction"
            value={query.dir}
            options={[
              ['desc', 'High to low'],
              ['asc', 'Low to high'],
            ]}
          />
          <div className="col-span-2 flex items-end gap-2 lg:col-span-3">
            <button className="btn btn-main">Show</button>
            <Link href="/queue" className="btn">
              Clear
            </Link>
          </div>
        </form>

        <p role="status" className="font-semibold">
          {count(total)} {total === 1 ? 'order line' : 'order lines'}
        </p>
        {rows.length === 0 ? (
          <p>Nothing matches. Clear a filter and try again.</p>
        ) : (
          <table className="w-full text-left text-sm max-md:block">
            <thead className="max-md:sr-only">
              <tr className="border-b border-line">
                {['Order line', 'Finding', 'Supplier', 'Spend area', 'Invoice date', 'Blocked for'].map(
                  (h) => (
                    <th key={h} scope="col" className="px-2 py-2">
                      {h}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody className="max-md:flex max-md:flex-col max-md:gap-2">
              {rows.map((r) => (
                <tr
                  key={r.caseId}
                  className="border-b border-line max-md:grid max-md:grid-cols-2 max-md:rounded-xl max-md:border-0 max-md:bg-row max-md:p-2 md:hover:bg-row"
                >
                  <td className="px-2 py-1 max-md:col-span-2">
                    <Link href={`/items/${r.caseId}`} className="link inline-flex min-h-8 items-center font-semibold">
                      {r.ebeln} / {r.ebelp}
                    </Link>
                  </td>
                  <td className="px-2 py-1 max-md:col-span-2">
                    <span className={`chip ${r.status === 'EXCEPTION' ? 'chip-fault' : ''}`}>
                      {reasonShort(r.reasonCode)}
                    </span>
                  </td>
                  <td className="px-2 py-1">{r.vendorName}</td>
                  <td className="px-2 py-1">{r.spendArea}</td>
                  <td className="px-2 py-1">{r.invoicedAt ? date(r.invoicedAt) : '–'}</td>
                  <td className="px-2 py-1 tabular-nums">
                    <span className="md:hidden">Blocked: </span>
                    {days(r.blockedDays)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <nav className="flex items-center justify-between gap-2" aria-label="Pages">
          {page > 1 ? (
            <Link className="btn" href={{ pathname: '/queue', query: params(query, page - 1) }}>
              Previous
            </Link>
          ) : (
            <span />
          )}
          <span className="text-sm">
            Page {page} of {pages}
          </span>
          {page < pages ? (
            <Link className="btn" href={{ pathname: '/queue', query: params(query, page + 1) }}>
              Next
            </Link>
          ) : (
            <span />
          )}
        </nav>
      </section>
      <AgentPanel
        key={JSON.stringify(params(query, 1))}
        queue={params(query, 1)}
        title="Ask about these invoices"
        suggestions={['Where should I start?']}
      />
    </>
  )
}
