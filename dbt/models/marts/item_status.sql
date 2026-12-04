-- One status per PO item, set by the rules engine, with the events that prove it.
select
    r.case_id,
    p.ebeln,
    p.ebelp,
    p.match_flow,
    r.status,
    r.reason_code,
    r.evidence_event_ids
from {{ ref('rule_results') }} r
join {{ ref('ekpo') }} p using (case_id)
