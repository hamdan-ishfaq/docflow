-- Every PO item is created exactly once.
select case_id, count(*) filter (where event_class = 'po_create') as creates
from {{ ref('stg_p2p_events') }}
group by case_id
having creates <> 1
