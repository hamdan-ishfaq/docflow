import type { ProposalView } from '../services/approvals'

export type ToolName =
  | 'get_item_trace'
  | 'find_similar_items'
  | 'vendor_history'
  | 'config_advice'
  | 'propose_action'
  | 'summarize_queue'

/** One visible step: which tool ran and what it found. */
export type Step = { tool: ToolName; input: string; found: string; ok: boolean }

export type Segment = {
  text: string
  /** event: proven by event IDs. tool: figures match a tool result. none: not checked. */
  proof: 'event' | 'tool' | 'none'
  eventIds: number[]
  tool?: ToolName
}

export type Answer = {
  mode: 'model' | 'rules'
  note: string
  segments: Segment[]
  /** Sentences removed because they cited something the tools never returned. */
  removed: number
  proposals: ProposalView[]
  cached: boolean
}

export type AgentMessage =
  | { type: 'step'; step: Step }
  | { type: 'answer'; answer: Answer }
  | { type: 'error'; message: string }
