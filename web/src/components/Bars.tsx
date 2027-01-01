import { count } from '@/lib/labels'

/** A bar chart that is also a table: every value is written next to its bar. */
export function Bars({
  caption,
  nameHeading,
  valueHeading,
  rows,
}: {
  caption: string
  nameHeading: string
  valueHeading: string
  rows: { name: string; value: number; label: string; note?: string }[]
}) {
  const max = Math.max(...rows.map((r) => r.value), 1)
  return (
    <table className="w-full table-fixed text-sm">
      <caption className="sr-only">{caption}</caption>
      <colgroup>
        <col className="w-2/5" />
        <col />
        <col className="w-16" />
      </colgroup>
      <thead className="sr-only">
        <tr>
          <th scope="col">{nameHeading}</th>
          <th scope="col">Bar</th>
          <th scope="col">{valueHeading}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name} className="hover:bg-row" title={`${row.name}: ${row.label} ${row.note ?? ''}`}>
            <th scope="row" className="w-2/5 py-1.5 pr-2 text-left font-normal break-words">
              {row.name}
              {row.note && <span className="block text-xs text-soft">{row.note}</span>}
            </th>
            <td className="py-1.5">
              <div
                aria-hidden="true"
                className="h-3.5 rounded-r-[4px] bg-[var(--bar)]"
                style={{ width: `${(100 * row.value) / max}%` }}
              />
            </td>
            <td className="w-16 py-1.5 pl-2 text-right font-semibold tabular-nums">
              {row.label || count(row.value)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
