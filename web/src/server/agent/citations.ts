import type { Segment, ToolName } from './types'

const SOURCE_TOOLS: ToolName[] = [
  'find_similar_items',
  'vendor_history',
  'config_advice',
  'summarize_queue',
]

/** What the tools really returned during one run. */
export type Seen = {
  eventIds: Set<number>
  /** Numbers that appeared in each tool's output. */
  numbers: Map<ToolName, Set<string>>
}

export const emptySeen = (): Seen => ({ eventIds: new Set(), numbers: new Map() })

// Vendor names, order numbers and dates contain digits that are not claimed figures.
const IDENTIFIERS = /\b(?:vendor|vendorID|user|batch|companyID)_\w+\b|\b\d+_\d+\b|\b\d{10}\b/g

export function numbersIn(text: string): string[] {
  const clean = text.replace(IDENTIFIERS, ' ').replace(/(\d),(?=\d{3}\b)/g, '$1')
  return (clean.match(/\d+(?:\.\d+)?/g) ?? []).map((n) => String(Number(n)))
}

/** Split into sentences, keeping a citation that follows the full stop with its sentence. */
export function sentences(text: string): string[] {
  return text
    .split(/\n+/)
    .flatMap((line) => line.split(/(?<=[.!?](?:\s*\[[^\]\n]*\])*)\s+(?!\[)/))
    .map((s) => s.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').trim())
    .filter(Boolean)
}

/**
 * Check every sentence against what the tools returned.
 * - Cites an event ID no tool returned, or a tool that was not run: removed.
 * - Cites only real event IDs: proven.
 * - Cites a tool, and every number in it is in that tool's output: from that tool.
 * - Anything else is kept but marked as not checked.
 * This proves that the citations exist, not that the sentence reads them correctly.
 */
export function checkCitations(text: string, seen: Seen): { segments: Segment[]; removed: number } {
  const segments: Segment[] = []
  let removed = 0
  for (const sentence of sentences(text)) {
    const ids = [...sentence.matchAll(/\bE(\d+)\b/g)].map((m) => Number(m[1]))
    const tools = SOURCE_TOOLS.filter((t) => sentence.includes(`[${t}]`))
    const clean = sentence
      .replace(/\s*\[(?:[^\]]*\bE\d+\b[^\]]*|[a-z_]+)\]/g, '')
      .replace(/\bE(\d+)\b/g, 'event $1')
      .trim()
    if (ids.some((id) => !seen.eventIds.has(id)) || tools.some((t) => !seen.numbers.has(t))) {
      removed += 1
      continue
    }
    if (!clean) continue
    const eventIds = [...new Set(ids)]
    const tool = tools[0]
    if (eventIds.length > 0) segments.push({ text: clean, proof: 'event', eventIds })
    else if (tool && numbersIn(clean).every((n) => tools.some((t) => seen.numbers.get(t)!.has(n))))
      segments.push({ text: clean, proof: 'tool', eventIds, tool })
    else segments.push({ text: clean, proof: 'none', eventIds })
  }
  return { segments, removed }
}
