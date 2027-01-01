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
  /** The events behind the sentence. Empty for counts and for what the log lacks. */
  eventIds: number[]
  tool: ToolName
}

export const toSegment = ({ text, eventIds, tool }: Segment): Segment => ({ text, eventIds, tool })

export type Answer = {
  mode: 'model' | 'rules'
  note: string
  segments: Segment[]
  proposals: ProposalView[]
  cached: boolean
}

export type AgentMessage =
  | { type: 'step'; step: Step }
  | { type: 'answer'; answer: Answer }
  | { type: 'error'; message: string }
