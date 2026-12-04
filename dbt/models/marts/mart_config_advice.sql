-- Where configuration review would pay most, per spend area and match flow.
-- The log does not record why an invoice was blocked (price or quantity) and
-- holds per-document values for under 2% of items, so this ranks where to look;
-- it does not claim a tolerance change would remove a given number of blocks.
--   blocked_item_days: blocked items x median days from invoice to release
--   paid_before_gr:    invoice-before-GR items cleared before any goods receipt;
--                      GR-based invoice verification (WEBRE) would have held them
with blocks as (
    select m.case_id,
           min(e.event_ts) filter (where e.event_class = 'block_release')              as released_at,
           min(e.event_ts) filter (where e.event_class in ('ir', 'subsequent_ir'))     as invoiced_at
    from {{ ref('mart_items') }} m
    join {{ ref('stg_p2p_events') }} e using (case_id)
    where list_contains(m.flag_codes, 'BLOCKED_THEN_RELEASED')
    group by m.case_id
),

per_area as (
    select
        coalesce(nullif(m.spend_area, ''), '(none)')                               as spend_area,
        m.flow,
        count(*)                                                                    as items,
        count(*) filter (where list_contains(m.flag_codes, 'BLOCKED_THEN_RELEASED')) as blocked_items,
        median(date_diff('minute', b.invoiced_at, b.released_at) / 1440.0)
            filter (where b.released_at >= b.invoiced_at)                           as median_days_blocked,
        count(*) filter (where m.reason_code = 'CLEARED_BEFORE_GR')                 as paid_before_gr
    from {{ ref('mart_items') }} m
    left join blocks b using (case_id)
    where m.flow like '3-way%'
    group by all
)

select
    *,
    round(100.0 * blocked_items / items, 1)                        as block_rate_pct,
    round(blocked_items * coalesce(median_days_blocked, 0))        as blocked_item_days,
    case
        when blocked_items >= 250 and blocked_items * 1.0 / items >= 0.15
            then 'Review tolerance keys: high block rate'
        when blocked_items >= 250
            then 'Review tolerance keys: high block volume'
    end                                                             as tolerance_advice,
    case
        when flow = '3-way match, invoice before GR' and paid_before_gr >= 25
            then 'Consider GR-based IV (WEBRE): invoices paid before goods arrived'
    end                                                             as gr_iv_advice
from per_area
where items >= 100
