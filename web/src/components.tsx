import { useState, type ReactNode } from "react";

import type { Ranked } from "./api";

const fmt = new Intl.NumberFormat("en");
export const n = (v: number | null | undefined) => (v == null ? "–" : fmt.format(v));

// ---- Tooltip: one floating box, fed by pointer and keyboard focus --------------------

type Tip = { x: number; y: number; value: string; label: string } | null;

export function useTooltip() {
  const [tip, setTip] = useState<Tip>(null);
  const bind = (value: string, label: string) => ({
    onPointerMove: (e: React.PointerEvent) => setTip({ x: e.clientX + 14, y: e.clientY + 14, value, label }),
    onPointerLeave: () => setTip(null),
    onFocus: (e: React.FocusEvent<HTMLElement>) => {
      const r = e.currentTarget.getBoundingClientRect();
      setTip({ x: r.right + 8, y: r.top, value, label });
    },
    onBlur: () => setTip(null),
  });
  // Values lead, labels follow; React renders text nodes, so labels never become HTML.
  const node = tip && (
    <div className="tooltip" style={{ left: tip.x, top: tip.y }} role="status">
      <strong>{tip.value}</strong>
      <span>{tip.label}</span>
    </div>
  );
  return { bind, node };
}

// ---- Card with a table-view toggle ----------------------------------------------------

export function Card(props: {
  title: string;
  sub?: string;
  className?: string;
  table?: ReactNode;
  busy?: boolean;
  children: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  return (
    <section className={`card ${props.className ?? ""}`}>
      <div className="card-head">
        <div>
          <h2>{props.title}</h2>
          {props.sub && <p className="sub">{props.sub}</p>}
        </div>
        {props.table && (
          <button onClick={() => setAsTable(!asTable)} aria-pressed={asTable}>
            {asTable ? "Chart" : "Table"}
          </button>
        )}
      </div>
      <div className={props.busy ? "refetching" : undefined}>{asTable ? props.table : props.children}</div>
    </section>
  );
}

// ---- Ranked horizontal bars (one series, one hue, value at the tip) -------------------

export function RankedBars(props: {
  rows: Ranked[];
  selected?: string;
  onSelect?: (key: string) => void;
  unit: string;
}) {
  const { bind, node } = useTooltip();
  const max = Math.max(1, ...props.rows.map((r) => r.items));
  if (!props.rows.length) return <p className="empty">Nothing for this selection.</p>;
  return (
    <div className="ranked">
      {props.rows.map((r) => (
        <Row key={r.key} r={r} max={max} {...props} bind={bind} />
      ))}
      {node}
    </div>
  );
}

function Row(props: {
  r: Ranked;
  max: number;
  selected?: string;
  onSelect?: (key: string) => void;
  unit: string;
  bind: ReturnType<typeof useTooltip>["bind"];
}) {
  const { r } = props;
  const label = r.label === r.key ? r.label : `${r.label} (${r.key})`;
  const share = (100 * r.items) / props.max;
  return (
    <div>
      <div className="name">
        {r.label}
        {r.label !== r.key && !r.key.startsWith("vendorID") && <span className="code-dim"> {r.key}</span>}
      </div>
      <div
        className="track"
        role="button"
        tabIndex={0}
        aria-pressed={props.selected === r.key}
        aria-label={`${label}: ${n(r.items)} ${props.unit}`}
        onClick={() => props.onSelect?.(r.key)}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && props.onSelect?.(r.key)}
        {...props.bind(`${n(r.items)} ${props.unit}`, label)}
      >
        <div className="barbox">
          <div className="bar" style={{ width: `${share}%`, minWidth: r.items ? 2 : 0 }} />
          <span className="val" style={{ left: `calc(${share}% + 6px)` }}>
            {n(r.items)}
          </span>
        </div>
      </div>
    </div>
  );
}

export function RankedTable(props: { rows: Ranked[]; head: string; unit: string }) {
  return (
    <table>
      <thead>
        <tr>
          <th>{props.head}</th>
          <th className="num">{props.unit}</th>
        </tr>
      </thead>
      <tbody>
        {props.rows.map((r) => (
          <tr key={r.key}>
            <td>{r.label === r.key ? r.label : `${r.label} (${r.key})`}</td>
            <td className="num">{n(r.items)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// ---- Tall segmented bar: one whole split into parts, share printed where it fits ------

export type Part = { key: string; label: string; value: number; color: string; ink: string };

export function SegmentedBar(props: { parts: Part[] }) {
  const { bind, node } = useTooltip();
  const total = props.parts.reduce((s, p) => s + p.value, 0) || 1;
  return (
    <>
      <div className="segbar" role="img" aria-label={props.parts.map((p) => `${p.label} ${n(p.value)}`).join(", ")}>
        {props.parts
          .filter((p) => p.value > 0)
          .map((p) => {
            const share = (100 * p.value) / total;
            return (
              <div
                key={p.key}
                className="seg"
                tabIndex={0}
                style={{ flexGrow: p.value, flexBasis: 0, background: p.color, color: p.ink }}
                {...bind(`${n(p.value)} items · ${share.toFixed(1)}%`, p.label)}
              >
                {share >= 7 ? `${Math.round(share)}%` : ""}
              </div>
            );
          })}
      </div>
      <div className="legend">
        {props.parts.map((p) => (
          <span key={p.key}>
            <i style={{ background: p.color }} />
            {p.label}
          </span>
        ))}
      </div>
      {node}
    </>
  );
}

// ---- Status word: icon + label, never color alone -------------------------------------

const STATUS: Record<string, { color: string; icon: string }> = {
  CLEAN: { color: "var(--good)", icon: "✓" },
  EXCEPTION: { color: "var(--critical)", icon: "!" },
  OPEN: { color: "var(--warning)", icon: "…" },
  CLOSED: { color: "var(--axis)", icon: "×" },
};

export function StatusLabel({ status }: { status: string }) {
  const s = STATUS[status] ?? { color: "var(--axis)", icon: "?" };
  return (
    <span className="status">
      <span className="dot" style={{ background: s.color }} aria-hidden />
      <span aria-hidden>{s.icon}</span>
      {status}
    </span>
  );
}
