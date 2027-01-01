import type { NextConfig } from 'next'

const config: NextConfig = {
  // PGlite loads its own WASM files; bundling it breaks the paths.
  serverExternalPackages: ['@electric-sql/pglite'],
  // Read from disk at run time, so the build has to be told to ship them.
  outputFileTracingIncludes: { '/**': ['./seed/**', './drizzle/**'] },
  turbopack: { root: import.meta.dirname },
  poweredByHeader: false,
  // `next dev` would otherwise write its own AGENTS.md into this folder.
  agentRules: false,
}

export default config
