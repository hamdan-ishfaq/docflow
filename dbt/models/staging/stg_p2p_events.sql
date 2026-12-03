-- One row per event, classified by the activity map.
-- user_kind separates people from batch jobs and vendor-side events (user NONE),
-- because segregation-of-duties and touch metrics only apply to people.
select
    e.event_id,
    e.case_id,
    e.event_seq,
    e.activity,
    m.event_class,
    m.sap_transaction,
    m.is_manual_touch,
    e.event_ts,
    e.user_id,
    case
        when e.user_id = 'NONE' then 'vendor'
        when e.user_id like 'batch%' then 'batch'
        else 'human'
    end                                         as user_kind,
    e.net_worth_eur,
    e.event_ts not between '{{ var("log_window_start") }}'::timestamptz
                       and '{{ var("log_window_end") }}'::timestamptz
                                                as is_suspect_ts
from {{ source('raw', 'raw_p2p_events') }} e
left join {{ ref('activity_map') }} m using (activity)
