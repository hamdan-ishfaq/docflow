-- EKPO: purchasing document item.
-- WEPOS (GR expected) and WEBRE (GR-based invoice verification) come straight from
-- the log and, with the item category, decide which match rules apply.
select
    c.purchasing_document        as ebeln,
    c.item                       as ebelp,
    c.case_id,
    c.item_type                  as pstyp,
    c.match_flow,
    c.gr_expected                as wepos,
    c.gr_based_iv                as webre,
    c.spend_classification,
    c.spend_area                 as matkl,     -- material group analogue
    c.sub_spend_area,
    i.po_net_value               as netwr,
    i.value_basis,
    case when i.is_deleted then 'L' end as loekz,  -- L = deleted
    i.created_at,
    i.created_by
from {{ ref('stg_p2p_cases') }} c
join {{ ref('stg_p2p_items') }} i using (case_id)
