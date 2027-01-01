-- One Business Partner per vendor requires one name per vendor.
select vendor from {{ ref('stg_p2p_cases') }}
group by vendor having count(distinct vendor_name) > 1
