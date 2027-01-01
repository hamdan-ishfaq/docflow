-- Coverage: every PO item gets a status, with at least one evidence event.
select p.case_id
from {{ ref('ekpo') }} p
left join {{ ref('item_status') }} s using (case_id)
where s.case_id is null or len(s.evidence_event_ids) = 0
