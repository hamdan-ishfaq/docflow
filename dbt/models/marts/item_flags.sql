-- Every match exception and control flag hit by a PO item, one row per flag.
-- kind = 'match' for match exceptions, 'control' for audit controls.
select
    r.case_id,
    f.code,
    case when f.code in ('RETRO_PO', 'SOD_CREATE_RECEIVE', 'SOD_CREATE_INVOICE',
                         'CHANGE_AFTER_GR', 'CHANGE_AFTER_IR')
         then 'control' else 'match' end as kind,
    f.evidence                           as evidence_event_ids
from {{ ref('rule_results') }} r, unnest(r.flags) as t(f)
