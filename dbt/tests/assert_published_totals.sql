-- The load must reproduce the totals published with BPI Challenge 2019.
-- Skipped on the CI sample (dbt build --vars '{full_data: false}').
{{ config(enabled=var('full_data', true)) }}
select 'items' as what, count(*) as actual, 251734 as expected
from {{ ref('ekpo') }} having count(*) <> 251734
union all
select 'documents', count(*), 76349 from {{ ref('ekko') }} having count(*) <> 76349
union all
select 'events', count(*), 1595923 from {{ ref('stg_p2p_events') }} having count(*) <> 1595923
