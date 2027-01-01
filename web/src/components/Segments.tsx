import type { Segment } from '@/server/agent/types'

const TOOL_NAMES: Record<string, string> = {
  vendor_history: 'supplier history',
  config_advice: 'setting advice',
  find_similar_items: 'similar items',
  summarize_queue: 'queue summary',
}

/** An answer, one sentence at a time, each with what stands behind it. */
export function Segments({ segments }: { segments: Segment[] }) {
  return (
    <ul className="flex flex-col gap-2">
      {segments.map((s, i) => (
        <li key={i}>
          <span>{s.text} </span>
          {s.eventIds.map((id) => (
            <a key={id} href={`#E${id}`} className="chip chip-proof mr-1">
              E{id}
            </a>
          ))}
          {s.proof === 'tool' && <span className="chip">from {TOOL_NAMES[s.tool!]}</span>}
          {s.proof === 'none' && <span className="chip chip-fault">no event proof</span>}
        </li>
      ))}
    </ul>
  )
}
