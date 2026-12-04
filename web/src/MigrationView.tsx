import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "./api";
import { Card, n, RankedBars, RankedTable } from "./components";
import { findingName } from "./names";

export function MigrationView() {
  const [finding, setFinding] = useState<string>();
  const [offset, setOffset] = useState(0);
  const summary = useQuery({ queryKey: ["migration"], queryFn: () => api.migration(undefined, 0) });
  const page = useQuery({
    queryKey: ["migration", finding, offset],
    queryFn: () => api.migration(finding, offset),
    enabled: !!finding,
    placeholderData: keepPreviousData,
  });
  if (summary.isError) {
    return <p className="empty">No readiness findings yet: run `make migration` and reload.</p>;
  }
  const rows = summary.data?.summary ?? [];
  const areas = [...new Set(rows.map((r) => r.area))];
  const cutover = rows[0]?.cutover;
  const selected = rows.find((r) => r.finding === finding);
  const total = selected?.count ?? 0;

  return (
    <div className="grid">
      <section className="card span-12">
        <h2>ECC to S/4HANA readiness as of {cutover ?? "…"}</h2>
        <p className="sub">
          What a conversion team would have to clean, close or migrate at cut-over. Only events before the cut-over count.
          Address, tax number, bank details, payment terms and reconciliation account are mandatory for BP/CVI but absent
          from the source log, so they are listed in the report as data gaps.
        </p>
      </section>
      {areas.map((area) => {
        const ranked = rows
          .filter((r) => r.area === area)
          .map((r) => ({ key: r.finding, label: findingName(r.finding), items: r.count }));
        const unit = area === "Business Partner" ? "vendors" : "PO items";
        return (
          <Card
            key={area}
            className="span-4"
            title={area}
            sub={`Counted in ${unit} · click for the list`}
            table={<RankedTable rows={ranked} head="Finding" unit={unit} />}
          >
            <RankedBars
              rows={ranked}
              unit={unit}
              selected={finding}
              onSelect={(k) => {
                setFinding(k === finding ? undefined : k);
                setOffset(0);
              }}
            />
          </Card>
        );
      })}
      {selected && (
        <section className="card span-12">
          <h2>
            {findingName(selected.finding)} <span className="code">{selected.finding}</span> {n(selected.count)}
          </h2>
          <p className="sub">{selected.meaning}</p>
          <div className={page.isPlaceholderData ? "refetching" : undefined}>
            <table>
              <thead>
                <tr>
                  <th>{selected.object_type === "VENDOR" ? "Vendor" : "PO / item"}</th>
                  <th>Vendor</th>
                  <th>{selected.object_type === "VENDOR" ? "Same name as" : "Evidence events"}</th>
                </tr>
              </thead>
              <tbody>
                {page.data?.findings.map((f) => (
                  <tr key={f.object_key}>
                    <td className="mono">{f.object_key}</td>
                    <td>{f.lifnr}</td>
                    <td className="mono">
                      {(f.object_type === "VENDOR" ? f.related_vendors : f.evidence_event_ids).join(", ") || "–"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {total > 25 && (
              <div className="pager">
                {n(offset + 1)}–{n(Math.min(offset + 25, total))} of {n(total)}
                <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 25))}>
                  Previous
                </button>
                <button disabled={offset + 25 >= total} onClick={() => setOffset(offset + 25)}>
                  Next
                </button>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
