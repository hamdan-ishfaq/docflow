'use client'

export default function Problem({ retry }: { error: Error; retry: () => void }) {
  return (
    <section className="card" role="alert">
      <h1 className="text-2xl font-bold">Something went wrong</h1>
      <p>The data could not be read. Nothing was changed.</p>
      <button className="btn btn-main mt-3" onClick={() => retry()}>
        Try again
      </button>
    </section>
  )
}
