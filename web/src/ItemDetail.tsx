import { useQuery } from "@tanstack/react-query";

import { api } from "./api";
import { n, StatusLabel } from "./components";
import { reasonName } from "./names";

export function ItemDetailPanel(props: { caseId: string; onClose: () => void }) {
  const q = useQuery({ queryKey: ["item", props.caseId], queryFn: () => api.item(props.caseId) });
  const d = q.data;
  return (
    <section className="card span-6" aria-live="polite">
      <div className="card-head">
        <div>
          <h2>
            Document flow <span className="mono">{d ? `${d.ebeln}/${d.ebelp}` : props.caseId}</span>
          </h2>
          <p className="sub">Every event of the item; the ones the rules cite are marked</p>
        </div>
        <button onClick={props.onClose}>Close</button>
      </div>
      {q.isError && <p className="empty">Could not load this item.</p>}
      {d && (
        <>
          <dl className="facts">
            <dt>Status</dt>
            <dd>
              <StatusLabel status={d.status} /> <span className="code">{d.reason_code}</span>{" "}
              {reasonName(d.reason_code)}
            </dd>
            <dt>Flags</dt>
            <dd>
              {d.flags.length
                ? d.flags.map((f) => (
                    <span key={f.code} className="code" title={reasonName(f.code)}>
                      {f.code}
                    </span>
                  ))
                : "none"}
            </dd>
            <dt>Vendor</dt>
            <dd>
              {d.vendor_name} ({d.vendor})
            </dd>
            <dt>Flow</dt>
            <dd>
              {d.flow} · {d.item_type} · company {d.company} · {d.spend_area}
            </dd>
            <dt>Manual touches</dt>
            <dd>{n(d.manual_touches)}</dd>
            {d.invoice_to_clear_days != null && (
              <>
                <dt>Invoice to clearing</dt>
                <dd>{d.invoice_to_clear_days} days</dd>
              </>
            )}
          </dl>
          <ol className="timeline">
            {d.events.map((e) => (
              <li key={e.event_id} className={e.evidence_for.length ? "evidence" : undefined}>
                <span className="when">{e.event_ts.slice(0, 16).replace("T", " ")}</span>
                <span className="mark" aria-hidden />
                <div>
                  <div className="what">
                    {e.activity}
                    {e.sap_transaction && <span className="meta"> · {e.sap_transaction}</span>}
                  </div>
                  <div className="meta">
                    event {e.event_id} · {e.user_id} ({e.user_kind})
                    {e.value != null && ` · value ${n(e.value)}`}
                    {e.is_suspect_ts && " · suspect timestamp"}
                  </div>
                  {e.evidence_for.length > 0 && (
                    <div className="ev">
                      <span aria-hidden>⚑ </span>Evidence for {e.evidence_for.join(", ")}
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ol>
          <p className="note-box">Values are anonymised by the dataset publisher; ratios hold, euro amounts do not.</p>
        </>
      )}
    </section>
  );
}
