"""Readiness checks as of a cut-over date.

Only events before the cut-over count, and only PO items created before it, so
the report shows what a conversion team would see on that day. Each finding
names its object and the events (or vendor numbers) behind it.
"""

from dataclasses import dataclass
from datetime import date

import duckdb

# Finding types, by area. Descriptions feed the report.
FINDINGS: dict[str, tuple[str, str]] = {
    "BP_DUPLICATE_NAME": (
        "Business Partner",
        "Vendor shares its name with another vendor number: decide merge or keep before CVI",
    ),
    "BP_MISSING_NAME": ("Business Partner", "Vendor has no name: BP conversion would fail"),
    "BP_INACTIVE": (
        "Business Partner",
        "No PO activity in the inactivity window: archive instead of migrating",
    ),
    "OPEN_PO": ("Open items", "Goods receipt expected, none posted: migrate as open PO"),
    "GR_NOT_INVOICED": ("Open items", "Goods received, not invoiced: open GR/IR balance"),
    "INVOICED_NOT_RECEIVED": ("Open items", "Invoiced, goods not received: open GR/IR balance"),
    "OPEN_AP_ITEM": ("Open items", "Invoice posted, not cleared: migrate as vendor open item"),
    "STALE_PO": (
        "Open items",
        "Not completed and no activity in the inactivity window: close before migration",
    ),
    "ORPHAN_GR_CANCEL": ("Orphan documents", "GR reversal with no earlier goods receipt"),
    "ORPHAN_CLEARING": ("Orphan documents", "Clearing with no earlier invoice"),
    "ACTIVITY_AFTER_DELETE": ("Orphan documents", "Postings after the item was deleted"),
}

# Mandatory for BP/CVI in a real conversion, and absent from the BPI 2019 log.
DATA_GAPS = (
    "Address (street, city, postal code, country)",
    "Tax number",
    "Bank details",
    "Payment terms",
    "Reconciliation account",
    "BP grouping and number range",
)


@dataclass(frozen=True)
class Params:
    cutover: date
    inactive_months: int = 6


FINDINGS_SQL = """
with ev as (
    select case_id, event_id, event_seq as seq, event_class as cls, event_ts as ts
    from stg_p2p_events where event_ts < $cutover
),
items as (
    select p.case_id, p.ebeln, p.ebelp, p.match_flow as flow, p.wepos, h.lifnr
    from ekpo p join ekko h using (ebeln)
    where p.created_at < $cutover
),
agg as (
    select i.*,
        count(*) filter (where cls = 'gr') - count(*) filter (where cls = 'gr_cancel') as n_gr,
        count(*) filter (where cls in ('ir', 'subsequent_ir'))
          - count(*) filter (where cls in ('ir_cancel', 'subsequent_ir_cancel')) as n_ir,
        max(seq) filter (where cls in ('ir', 'subsequent_ir')) as last_ir_seq,
        max(seq) filter (where cls = 'clear') as last_clear_seq,
        max(seq) filter (where cls = 'po_delete') as last_delete_seq,
        max(seq) filter (where cls = 'po_reactivate') as last_reactivate_seq,
        max(ts) as last_ts,
        arg_max(event_id, seq) as last_event_id,
        list(event_id order by seq) filter (where cls = 'po_create') as create_ids,
        list(event_id order by seq) filter (where cls = 'gr') as gr_ids,
        list(event_id order by seq) filter (where cls in ('ir', 'subsequent_ir')) as ir_ids,
        arg_max(event_id, seq) filter (where cls in ('ir', 'subsequent_ir')) as last_ir_id
    from items i join ev using (case_id)
    group by all
),
state as (
    select *,
        last_delete_seq is not null
          and (last_reactivate_seq is null or last_reactivate_seq < last_delete_seq) as deleted,
        n_ir > 0 and last_clear_seq is not null and last_clear_seq > last_ir_seq as cleared
    from agg
),
po_findings as (
    select 'OPEN_PO' as finding, case_id, create_ids as evidence from state
    where not deleted and wepos and n_gr <= 0 and flow <> '2-way match'
    union all
    select 'GR_NOT_INVOICED', case_id, gr_ids from state
    where not deleted and n_gr > 0 and n_ir <= 0 and flow <> 'Consignment'
    union all
    select 'INVOICED_NOT_RECEIVED', case_id, ir_ids from state
    where not deleted and n_ir > 0 and n_gr <= 0 and flow like '3-way%'
    union all
    select 'OPEN_AP_ITEM', case_id, [last_ir_id] from state
    where n_ir > 0 and not cleared
    union all
    select 'STALE_PO', case_id, [last_event_id] from state
    where not deleted and not cleared
      and not (flow = 'Consignment' and n_gr > 0)
      and last_ts < $cutover - to_months($inactive_months)
),
orphans as (
    select 'ORPHAN_GR_CANCEL' as finding, e.case_id, list(e.event_id order by e.seq) as evidence
    from ev e join items using (case_id)
    where e.cls = 'gr_cancel' and not exists (
        select 1 from ev g where g.case_id = e.case_id and g.cls = 'gr' and g.seq < e.seq)
    group by all
    union all
    select 'ORPHAN_CLEARING', e.case_id, list(e.event_id order by e.seq)
    from ev e join items using (case_id)
    where e.cls = 'clear' and not exists (
        select 1 from ev i where i.case_id = e.case_id
          and i.cls in ('ir', 'subsequent_ir') and i.seq < e.seq)
    group by all
    union all
    select 'ACTIVITY_AFTER_DELETE', e.case_id, list(e.event_id order by e.seq)
    from ev e join state s using (case_id)
    where s.deleted and e.seq > s.last_delete_seq
    group by all
),
vendors as (
    select v.lifnr, v.name1, lower(trim(coalesce(v.name1, ''))) as norm,
           max(e.ts) as last_ts
    from lfa1 v
    join items i using (lifnr)
    join ev e using (case_id)
    group by all
),
vendor_findings as (
    select 'BP_DUPLICATE_NAME' as finding, a.lifnr,
           list(b.lifnr order by b.lifnr) as others
    from vendors a join vendors b on a.norm = b.norm and a.lifnr <> b.lifnr
    where a.norm <> ''
    group by all
    union all
    select 'BP_MISSING_NAME', lifnr, [] from vendors where norm = ''
    union all
    select 'BP_INACTIVE', lifnr, [] from vendors
    where last_ts < $cutover - to_months($inactive_months)
)
select f.finding, 'PO_ITEM' as object_type, i.ebeln || '/' || i.ebelp as object_key,
       i.lifnr, f.evidence as evidence_event_ids, [] :: varchar[] as related_vendors
from (select * from po_findings union all select * from orphans) f
join items i using (case_id)
union all
select finding, 'VENDOR', lifnr, lifnr, [] :: bigint[], others
from vendor_findings
"""


def findings(con: duckdb.DuckDBPyConnection, params: Params) -> duckdb.DuckDBPyRelation:
    """All findings as of the cut-over date, one row per finding and object."""
    return con.sql(
        FINDINGS_SQL,
        params={"cutover": params.cutover, "inactive_months": params.inactive_months},
    )
