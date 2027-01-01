'use client'

import { useRef, useState } from 'react'
import { ACTIONS } from '@/lib/actions'
import { dateTime } from '@/lib/labels'
import type { ProposalView } from '@/server/services/approvals'

export function ProposalCard({ initial }: { initial: ProposalView }) {
  const [proposal, setProposal] = useState(initial)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  // One key for each choice, kept across retries, so a retry cannot run twice.
  const keys = useRef<Record<string, string>>({})
  const action = ACTIONS[proposal.action]

  async function choose(decision: 'approve' | 'reject') {
    setBusy(true)
    setError('')
    keys.current[decision] ??= crypto.randomUUID()
    try {
      const response = await fetch(`/api/proposals/${proposal.id}/decision`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ decision, idempotencyKey: keys.current[decision] }),
      })
      const body = await response.json()
      if (!response.ok) setError(body.error ?? 'It did not work. Try again.')
      else setProposal(body.proposal)
    } catch {
      setError('No connection. Try again.')
    }
    setBusy(false)
  }

  return (
    <section
      className="rounded-2xl border border-line bg-surface p-4"
      aria-label={`Proposed action: ${action.label}`}
    >
      <p className="chip">Simulated action</p>
      <h3 className="mt-2 text-lg font-bold">{action.label}</h3>
      <p>{proposal.rationale}</p>
      <p className="mt-1 text-sm text-soft">
        Proof: {proposal.eventIds.map((id) => `E${id}`).join(', ')}
      </p>
      {proposal.decision === null ? (
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn btn-main" disabled={busy} onClick={() => choose('approve')}>
            Approve
          </button>
          <button className="btn" disabled={busy} onClick={() => choose('reject')}>
            Reject
          </button>
        </div>
      ) : (
        <p className="mt-3 font-bold" role="status">
          {proposal.decision === 'approve' ? 'Approved. ' : 'Rejected. Nothing was run. '}
          {proposal.result}
        </p>
      )}
      {error && (
        <p className="mt-2 font-semibold text-fault" role="alert">
          {error}
        </p>
      )}
      <h4 className="mt-4 text-sm font-bold">History (audit trail)</h4>
      <ul className="text-sm text-soft">
        {proposal.audit.map((entry, i) => (
          <li key={i}>
            {dateTime(entry.at)} UTC: {entry.entry}
          </li>
        ))}
      </ul>
    </section>
  )
}
