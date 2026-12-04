// Typed client for the DocFlow API. Every status shown comes from the rules engine.

export type Filters = {
  month?: string;
  company?: string;
  spend_area?: string;
  flow?: string;
  vendor?: string;
  reason?: string;
  code?: string;
};

export type Kpis = {
  items: number;
  clean: number;
  exceptions: number;
  open: number;
  closed: number;
  first_pass_match_rate: number | null;
  touchless_rate: number | null;
  invoice_to_clear_days_median: number | null;
  retro_po_share: number | null;
  sod_conflicts: number;
};

export type Ranked = { key: string; label: string; items: number };

export type ItemRow = {
  case_id: string;
  ebeln: string;
  ebelp: string;
  company: string;
  vendor: string;
  vendor_name: string;
  spend_area: string;
  month: string;
  flow: string;
  status: string;
  reason_code: string;
  flag_codes: string[];
};

export type ItemEvent = {
  event_id: number;
  event_ts: string;
  activity: string;
  event_class: string;
  sap_transaction: string | null;
  user_id: string;
  user_kind: string;
  value: number | null;
  is_suspect_ts: boolean;
  evidence_for: string[];
};

export type ItemDetail = ItemRow & {
  item_type: string;
  manual_touches: number;
  invoice_to_clear_days: number | null;
  flags: { code: string; kind: string; evidence_event_ids: number[] }[];
  events: ItemEvent[];
};

export type FilterValues = Record<"company" | "spend_area" | "month" | "flow" | "reason" | "code", string[]>;

export type Migration = {
  summary: { finding: string; object_type: string; count: number; cutover: string; area: string; meaning: string }[];
  findings: {
    finding: string;
    object_type: string;
    object_key: string;
    lifnr: string;
    evidence_event_ids: number[];
    related_vendors: string[];
  }[];
};

function query(params: Record<string, string | number | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}

async function get<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
  const res = await fetch(path + query(params));
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const api = {
  filters: () => get<FilterValues>("/filters"),
  kpis: (f: Filters) => get<Kpis>("/kpis", f),
  exceptions: (f: Filters, by: string, kind: "status" | "control" = "status", limit = 10) =>
    get<Ranked[]>("/exceptions", { ...f, by, kind, limit }),
  items: (f: Filters, offset: number, status?: string) =>
    get<{ total: number; items: ItemRow[] }>("/items", { ...f, status, limit: 25, offset }),
  item: (caseId: string) => get<ItemDetail>(`/items/${encodeURIComponent(caseId)}`),
  migration: (finding?: string, offset = 0) => get<Migration>("/migration", { finding, limit: 25, offset }),
};
