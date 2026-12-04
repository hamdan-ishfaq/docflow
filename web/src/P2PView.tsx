import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api, type Filters } from "./api";
import { Card, n, RankedBars, RankedTable, SegmentedBar, StatusLabel } from "./components";
import { ItemDetailPanel } from "./ItemDetail";
import { reasonName } from "./names";

export function P2PView(props: { filters: Filters; setFilter: (k: keyof Filters, v?: string) => void }) {
  const f = props.filters;
  const opts = { placeholderData: keepPreviousData };
  const kpis = useQuery({ queryKey: ["kpis", f], queryFn: () => api.kpis(f), ...opts });
  const reasons = useQuery({ queryKey: ["exc", "reason", f], queryFn: () => api.exceptions(f, "reason"), ...opts });
  const controls = useQuery({
    queryKey: ["exc", "control", f],
    queryFn: () => api.exceptions(f, "reason", "control"),
    ...opts,
  });
  const vendors = useQuery({ queryKey: ["exc", "vendor", f], queryFn: () => api.exceptions(f, "vendor"), ...opts });
  const k = kpis.data;

  const named = (rows = reasons.data ?? []) => rows.map((r) => ({ ...r, label: reasonName(r.key) }));

  return (
    <div className="grid">
      <div className="span-12 kpis" aria-busy={kpis.isFetching}>
        <section className={`card tile hero ${kpis.isPlaceholderData ? "refetching" : ""}`}>
          <div className="label">First-pass match rate</div>
          <div className="value">{k?.first_pass_match_rate == null ? "–" : `${k.first_pass_match_rate}%`}</div>
          <div className="note">Invoiced items cleared with no exception (consignment excluded)</div>
        </section>
        <Tile label="Touchless rate" value={k?.touchless_rate} unit="%" note="No manual touch by a person" />
        <Tile label="Invoice to clearing" value={k?.invoice_to_clear_days_median} unit=" days" note="Median, first invoice to clearing" />
        <Tile label="Exceptions" value={k?.exceptions} note={`of ${n(k?.items)} items`} />
        <Tile label="After-the-fact POs" value={k?.retro_po_share} unit="%" note="Vendor invoiced before the PO" />
        <Tile label="SoD conflicts" value={k?.sod_conflicts} note="Creator also received or invoiced" />
      </div>

      <Card
        className="span-12"
        title="Status of every item"
        sub="Set by the rules engine; one status per PO item"
        busy={kpis.isPlaceholderData}
        table={
          k && (
            <table>
              <tbody>
                {(["clean", "exceptions", "open", "closed"] as const).map((s) => (
                  <tr key={s}>
                    <td>{s}</td>
                    <td className="num">{n(k[s])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
      >
        {k && (
          <SegmentedBar
            parts={[
              { key: "clean", label: "Clean", value: k.clean, color: "var(--series-1)", ink: "var(--ink-on-1)" },
              { key: "exc", label: "Exception", value: k.exceptions, color: "var(--series-2)", ink: "var(--ink-on-2)" },
              { key: "open", label: "Open at log end", value: k.open, color: "var(--series-3)", ink: "var(--ink-on-3)" },
              { key: "closed", label: "Closed (deleted)", value: k.closed, color: "var(--series-4)", ink: "var(--ink-on-4)" },
            ]}
          />
        )}
      </Card>

      <Card
        className="span-4"
        title="Exceptions by reason"
        sub="Items with status EXCEPTION · click to filter"
        busy={reasons.isPlaceholderData}
        table={<RankedTable rows={named()} head="Reason" unit="Items" />}
      >
        <RankedBars
          rows={named()}
          unit="items"
          selected={f.reason}
          onSelect={(key) => props.setFilter("reason", f.reason === key ? undefined : key)}
        />
      </Card>
      <Card
        className="span-4"
        title="Control flags"
        sub="Audit checks; an item can have several · click to filter"
        busy={controls.isPlaceholderData}
        table={<RankedTable rows={named(controls.data)} head="Control" unit="Items" />}
      >
        <RankedBars
          rows={named(controls.data)}
          unit="items"
          selected={f.code}
          onSelect={(key) => props.setFilter("code", f.code === key ? undefined : key)}
        />
      </Card>
      <Card
        className="span-4"
        title="Top 10 vendors by exceptions"
        sub="Click a vendor to see its items"
        busy={vendors.isPlaceholderData}
        table={<RankedTable rows={vendors.data ?? []} head="Vendor" unit="Exceptions" />}
      >
        <RankedBars
          rows={vendors.data ?? []}
          unit="exceptions"
          selected={f.vendor}
          onSelect={(key) => props.setFilter("vendor", f.vendor === key ? undefined : key)}
        />
      </Card>

      <ItemList filters={f} />
    </div>
  );
}

function Tile(props: { label: string; value: number | null | undefined; unit?: string; note: string }) {
  return (
    <section className="card tile">
      <div className="label">{props.label}</div>
      <div className="value">
        {props.value == null ? "–" : props.unit ? `${props.value}${props.unit}` : n(props.value)}
      </div>
      <div className="note">{props.note}</div>
    </section>
  );
}

function ItemList({ filters }: { filters: Filters }) {
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<string>("EXCEPTION");
  // ?item=<case id> opens an item directly, so a drill-down can be linked to
  const [selected, setSelectedState] = useState<string | undefined>(
    () => new URLSearchParams(location.search).get("item") ?? undefined,
  );
  const setSelected = (id?: string) => {
    const q = new URLSearchParams(location.search);
    if (id) q.set("item", id);
    else q.delete("item");
    history.replaceState(null, "", `${location.pathname}${q.size ? `?${q}` : ""}${location.hash}`);
    setSelectedState(id);
  };
  const key = JSON.stringify({ filters, status });
  const [lastKey, setLastKey] = useState(key);
  if (key !== lastKey) {
    setLastKey(key);
    setOffset(0);
  }
  const items = useQuery({
    queryKey: ["items", filters, status, offset],
    queryFn: () => api.items(filters, offset, status || undefined),
    placeholderData: keepPreviousData,
  });
  const page = items.data;
  return (
    <>
      <section className={`card ${selected ? "span-6" : "span-12"}`}>
        <div className="card-head">
          <div>
            <h2>Items</h2>
            <p className="sub">{page ? `${n(page.total)} items match the filters` : "Loading"} · click a row for its document flow</p>
          </div>
          <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
            <option value="">All statuses</option>
            <option>EXCEPTION</option>
            <option>OPEN</option>
            <option>CLEAN</option>
            <option>CLOSED</option>
          </select>
        </div>
        <div className={items.isPlaceholderData ? "refetching" : undefined}>
          <table>
            <thead>
              <tr>
                <th>PO / item</th>
                <th>Vendor</th>
                {!selected && <th>Flow</th>}
                <th>Status</th>
                <th>Reason and flags</th>
              </tr>
            </thead>
            <tbody>
              {page?.items.map((it) => (
                <tr
                  key={it.case_id}
                  className="click"
                  aria-selected={selected === it.case_id}
                  tabIndex={0}
                  onClick={() => setSelected(it.case_id)}
                  onKeyDown={(e) => e.key === "Enter" && setSelected(it.case_id)}
                >
                  <td className="mono">
                    {it.ebeln}/{it.ebelp}
                  </td>
                  <td>{it.vendor_name}</td>
                  {!selected && <td>{it.flow.replace("3-way match, ", "3-way, ")}</td>}
                  <td>
                    <StatusLabel status={it.status} />
                  </td>
                  <td>
                    <span className="code">{it.reason_code}</span>
                    {it.flag_codes
                      .filter((c) => c !== it.reason_code)
                      .map((c) => (
                        <span className="code" key={c}>
                          {c}
                        </span>
                      ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {page && page.total === 0 && <p className="empty">No items for these filters.</p>}
          {page && page.total > 25 && (
            <div className="pager">
              {n(offset + 1)}–{n(Math.min(offset + 25, page.total))} of {n(page.total)}
              <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 25))}>
                Previous
              </button>
              <button disabled={offset + 25 >= page.total} onClick={() => setOffset(offset + 25)}>
                Next
              </button>
            </div>
          )}
        </div>
      </section>
      {selected && <ItemDetailPanel caseId={selected} onClose={() => setSelected(undefined)} />}
    </>
  );
}
