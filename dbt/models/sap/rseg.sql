-- RSEG: supplier invoice item, referencing the PO item it invoices.
select
    b.belnr,
    extract(year from b.posted_at)::int as gjahr,
    1                            as buzei,
    b.ebeln,
    b.ebelp,
    b.wrbtr,
    case when b.vgabe = '3' then 'X' end as tbtkz   -- X = subsequent debit
from {{ ref('ekbe') }} b
where b.vgabe in ('2', '3')
