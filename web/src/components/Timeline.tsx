import { dateTime, flagLabel, person, stage } from '@/lib/labels'
import type { ItemDetail } from '@/server/services/items'

/** The document flow of one item. Events that prove a finding are marked. */
export function Timeline({ events }: { events: ItemDetail['events'] }) {
  return (
    <ol className="flex flex-col gap-1" aria-label="Events in time order">
      {events.map((e) => (
        <li
          key={e.eventId}
          id={`E${e.eventId}`}
          className={`event ${e.proves.length ? 'event-proof' : ''}`}
        >
          <div className="flex flex-wrap items-baseline justify-between gap-x-3">
            <p className="font-semibold">
              <span className="chip mr-2">{stage(e.eventClass)}</span>
              {e.activity}
            </p>
            <span className="chip chip-proof">E{e.eventId}</span>
          </div>
          <p className="text-sm text-soft">
            {dateTime(e.ts)} UTC · by {person(e.userId, e.userKind)}
            {e.tx && ` · SAP ${e.tx}`}
            {e.isSuspectTs && ' · date looks wrong in the source data'}
          </p>
          {e.proves.length > 0 && (
            <p className="text-sm font-semibold">Proof for: {e.proves.map(flagLabel).join(', ')}</p>
          )}
        </li>
      ))}
    </ol>
  )
}
