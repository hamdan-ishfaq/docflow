import { describe, expect, it } from 'vitest'
import { checkCitations, emptySeen, sentences } from '@/server/agent/citations'

const seen = () => {
  const s = emptySeen()
  s.eventIds.add(10).add(11)
  s.numbers.set('vendor_history', new Set(['12', '40', '30']))
  return s
}

describe('citation check', () => {
  it('keeps a sentence whose events came from a tool', () => {
    const { segments, removed } = checkCitations('The goods arrived. [E10, E11]', seen())
    expect(removed).toBe(0)
    expect(segments).toEqual([{ text: 'The goods arrived.', proof: 'event', eventIds: [10, 11] }])
  })

  it('removes a sentence that cites an invented event, also next to a real one', () => {
    const result = checkCitations('Paid late [E99]. Blocked [E10] [E98]. Also event E97 says so.', seen())
    expect(result).toEqual({ segments: [], removed: 3 })
  })

  it('marks a sentence with no citation', () => {
    const [segment] = checkCitations('The price was wrong.', seen()).segments
    expect(segment?.proof).toBe('none')
  })

  it('accepts a tool citation only when every number is in that tool result', () => {
    const text = '12 of 40 items were blocked, 30% of them. [vendor_history] 99 were late. [vendor_history]'
    expect(checkCitations(text, seen()).segments.map((s) => s.proof)).toEqual(['tool', 'none'])
  })

  it('removes a citation of a tool that never ran', () => {
    expect(checkCitations('Check limits. [config_advice]', seen()).removed).toBe(1)
  })

  it('does not count the digits of a supplier or order number as figures', () => {
    const text = 'vendor_0393 has 12 blocked items on order 4507001341_00010. [vendor_history]'
    expect(checkCitations(text, seen()).segments[0]?.proof).toBe('tool')
  })

  it('splits sentences and keeps the citation with its sentence', () => {
    expect(sentences('One. [E1] Two [E2].\n- Three')).toEqual(['One. [E1]', 'Two [E2].', 'Three'])
  })
})
