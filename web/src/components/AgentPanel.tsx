'use client'

import { useState } from 'react'
import type { AgentMessage, Answer, Step } from '@/server/agent/types'
import { ProposalCard } from './ProposalCard'
import { Segments } from './Segments'

const TOOL_LABELS: Record<Step['tool'], string> = {
  get_item_trace: 'Read the event history',
  find_similar_items: 'Looked for similar items',
  vendor_history: 'Checked the supplier history',
  config_advice: 'Checked SAP setting advice',
  propose_action: 'Proposed an action',
  summarize_queue: 'Summed up the work queue',
}

export function AgentPanel({
  caseId,
  queue,
  title,
  suggestions,
}: {
  caseId?: string
  queue?: Record<string, string>
  title: string
  suggestions: string[]
}) {
  const [question, setQuestion] = useState('')
  const [steps, setSteps] = useState<Step[]>([])
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function ask(text: string) {
    if (!text.trim() || busy) return
    setBusy(true)
    setSteps([])
    setAnswer(null)
    setError('')
    const handle = (line: string) => {
      const message = JSON.parse(line) as AgentMessage
      if (message.type === 'step') setSteps((all) => [...all, message.step])
      else if (message.type === 'answer') setAnswer(message.answer)
      else setError(message.message)
    }
    try {
      const response = await fetch('/api/agent', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ question: text, caseId, queue }),
      })
      if (!response.ok || !response.body) {
        const body = await response.json().catch(() => ({}))
        setError(body.error ?? 'It did not work. Try again.')
      } else {
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
        let buffer = ''
        for (;;) {
          const { value, done } = await reader.read()
          if (done) break
          const lines = (buffer + value).split('\n')
          buffer = lines.pop() ?? ''
          lines.filter(Boolean).forEach(handle)
        }
      }
    } catch {
      setError('The connection broke. Try again.')
    }
    setBusy(false)
  }

  return (
    <section className="card flex flex-col gap-3" aria-label={title}>
      <h2 className="text-lg font-bold">{title}</h2>
      <div className="flex flex-wrap gap-2">
        {suggestions.map((s) => (
          <button key={s} className="btn text-sm" disabled={busy} onClick={() => ask(s)}>
            {s}
          </button>
        ))}
      </div>
      <form
        className="flex flex-wrap gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          void ask(question)
        }}
      >
        <label className="sr-only" htmlFor="question">
          Your question
        </label>
        <input
          id="question"
          className="field flex-1 basis-56"
          maxLength={300}
          placeholder="Your question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button className="btn btn-main" disabled={busy || !question.trim()}>
          Ask
        </button>
      </form>

      <div aria-live="polite" className="flex flex-col gap-3">
        {steps.length > 0 && (
          <ol className="flex flex-col gap-1 text-sm" aria-label="What the assistant did">
            {steps.map((step, i) => (
              <li key={i} className="rounded-xl bg-row px-3 py-2">
                <span className="font-semibold">
                  {i + 1}. {TOOL_LABELS[step.tool]}
                </span>
                <code className="ml-2 text-xs text-soft">{step.tool}</code>
                <span className={`block ${step.ok ? 'text-soft' : 'text-fault'}`}>{step.found}</span>
              </li>
            ))}
          </ol>
        )}
        {busy && <p className="text-soft">Working…</p>}
        {answer && (
          <div className="flex flex-col gap-3">
            <p className="text-sm font-semibold">
              {answer.note}
              {answer.cached && ' Saved answer from earlier.'}
            </p>
            <Segments segments={answer.segments} />
            {answer.removed > 0 && (
              <p className="text-sm text-fault">
                Sentences removed because they pointed to proof that does not exist: {answer.removed}
              </p>
            )}
            {answer.proposals.map((p) => (
              <ProposalCard key={p.id} initial={p} />
            ))}
          </div>
        )}
        {error && (
          <p role="alert" className="font-semibold text-fault">
            {error}
          </p>
        )}
      </div>
    </section>
  )
}
