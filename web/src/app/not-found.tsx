import Link from 'next/link'

export default function NotFound() {
  return (
    <section className="card">
      <h1 className="text-2xl font-bold">This page does not exist</h1>
      <p>The sample holds 5,000 order lines, so not every order number is here.</p>
      <Link href="/queue" className="btn btn-main mt-3">
        Open the work queue
      </Link>
    </section>
  )
}
