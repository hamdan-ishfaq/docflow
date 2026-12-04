-- Within an item, file order must match time order.
select event_id
from (
    select event_id,
           event_ts < lag(event_ts) over (partition by case_id order by event_seq) as backwards
    from {{ ref('stg_p2p_events') }}
)
where backwards
