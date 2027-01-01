'use client'

import { useEffect } from 'react'

/** Starts loading the database while the visitor reads the start page. */
export function WarmUp() {
  useEffect(() => {
    // Only a head start: without it the next page loads the database itself.
    fetch('/api/ready').catch(() => {})
  }, [])
  return null
}
