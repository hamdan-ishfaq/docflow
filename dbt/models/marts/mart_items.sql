-- One row per PO item with everything the dashboard filters and counts on.
--   touchless: no manual touch by a person (PO changes, deletions, blocks,
--              reversals, payment-block releases; see seeds/activity_map.csv)
--   invoice_to_clear_days: first invoice receipt to the first clearing after it
with ev as (
    select * from {{ ref('stg_p2p_events') }}
),

per_item as (
    select
        case_id,
        count(*) filter (where is_manual_touch and user_kind = 'human') as manual_touches,
        min(event_ts) filter (where event_class in ('ir', 'subsequent_ir'))  as first_ir_at
    from ev
    group by case_id
),

clear_after_ir as (
    select p.case_id, min(e.event_ts) as cleared_at
    from per_item p
    join ev e on e.case_id = p.case_id and e.event_class = 'clear' and e.event_ts >= p.first_ir_at
    group by p.case_id
),

flags as (
    select case_id, list(code order by code) as flag_codes
    from {{ ref('item_flags') }}
    group by case_id
)

select
    p.case_id,
    p.ebeln,
    p.ebelp,
    h.bukrs                                   as company,
    h.lifnr                                   as vendor,
    v.name1                                   as vendor_name,
    p.matkl                                   as spend_area,
    strftime(p.created_at, '%Y-%m')           as month,
    p.match_flow                              as flow,
    p.pstyp                                   as item_type,
    s.status,
    s.reason_code,
    coalesce(f.flag_codes, [])                as flag_codes,
    i.manual_touches,
    i.manual_touches = 0                      as is_touchless,
    round(date_diff('minute', i.first_ir_at, c.cleared_at) / 1440.0, 1) as invoice_to_clear_days
from {{ ref('ekpo') }} p
join {{ ref('ekko') }} h on h.ebeln = p.ebeln
join {{ ref('lfa1') }} v on v.lifnr = h.lifnr
join {{ ref('item_status') }} s on s.case_id = p.case_id
join per_item i on i.case_id = p.case_id
left join clear_after_ir c on c.case_id = p.case_id
left join flags f on f.case_id = p.case_id
