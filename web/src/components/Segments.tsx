import type { Segment, ToolName } from '@/server/agent/types'

const TOOL_NAMES: Record<ToolName, string> = {
  get_item_trace: 'event history',
  propose_action: 'proposal',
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
          {s.eventIds.length === 0 && <span className="chip">from {TOOL_NAMES[s.tool]}</span>}
        </li>
      ))}
    </ul>
  )
}
