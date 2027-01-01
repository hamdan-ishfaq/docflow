import { GLOSSARY } from '@/lib/labels'

export function Glossary() {
  return (
    <details>
      <summary className="cursor-pointer py-2 font-semibold">What the SAP words mean</summary>
      <dl className="grid gap-2 text-sm">
        {GLOSSARY.map(([term, meaning]) => (
          <div key={term}>
            <dt className="font-semibold">{term}</dt>
            <dd className="text-soft">{meaning}</dd>
          </div>
        ))}
      </dl>
    </details>
  )
}
