-- Item-level facts derived from events, reused by the SAP-shaped models.
--
-- value_basis: BPI 2019 events carry "Cumulative net worth (EUR)". For about 98%
-- of items every event holds the same number, the PO item's net value, so GR and
-- invoice amounts cannot be told apart. Only where the value changes between
-- events does it describe the individual document ('document'); otherwise it is
-- the item value repeated ('item'). Value rules use document values only.
with ev as (
    select * from {{ ref('stg_p2p_events') }}
),

created as (
    select case_id, event_id as created_event_id, event_ts as created_at,
           user_id as created_by, net_worth_eur as po_net_value
    from ev
    where event_class = 'po_create'
),

deletion as (
    -- An item is deleted when its last delete is not followed by a reactivation.
    select case_id,
           max(event_ts) filter (where event_class = 'po_delete')     as last_delete_at,
           max(event_ts) filter (where event_class = 'po_reactivate') as last_reactivate_at
    from ev
    group by case_id
),

values_seen as (
    select case_id, count(distinct net_worth_eur) as distinct_values
    from ev
    group by case_id
)

select
    c.case_id,
    c.created_event_id,
    c.created_at,
    c.created_by,
    c.po_net_value,
    d.last_delete_at is not null
        and (d.last_reactivate_at is null or d.last_reactivate_at < d.last_delete_at)
                                                as is_deleted,
    case when v.distinct_values > 1 then 'document' else 'item' end as value_basis
from created c
join deletion d using (case_id)
join values_seen v using (case_id)
