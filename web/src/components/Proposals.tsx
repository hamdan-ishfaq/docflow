'use client'

import { useState } from 'react'
import { ACTIONS, type ActionId } from '@/lib/actions'
import type { ProposalView } from '@/server/services/approvals'
import { ProposalCard } from './ProposalCard'

/** Existing proposals for an item, and buttons for the ones not made yet. */
export function Proposals({
  caseId,
  actions,
  initial,
}: {
  caseId: string
  actions: ActionId[]
  initial: ProposalView[]
}) {
  const [proposals, setProposals] = useState(initial)
  const [error, setError] = useState('')
  const open = actions.filter((a) => !proposals.some((p) => p.action === a))

  async function propose(action: ActionId) {
    setError('')
    try {
      const response = await fetch('/api/proposals', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ caseId, action }),
      })
      const body = await response.json()
      if (!response.ok) setError(body.error ?? 'It did not work. Try again.')
      else setProposals((all) => [...all.filter((p) => p.id !== body.proposal.id), body.proposal])
    } catch {
      setError('No connection. Try again.')
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {proposals.map((p) => (
        <ProposalCard key={p.id} initial={p} />
      ))}
      {open.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {open.map((action) => (
            <button key={action} className="btn" onClick={() => propose(action)}>
              Propose: {ACTIONS[action].label.toLowerCase()}
            </button>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="font-semibold text-fault">
          {error}
        </p>
      )}
    </div>
  )
}
