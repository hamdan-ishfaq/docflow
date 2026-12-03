{{ config(severity = 'warn') }}
-- Events dated outside the log window are kept but reported.
select event_id, case_id, activity, event_ts
from {{ ref('stg_p2p_events') }}
where is_suspect_ts
