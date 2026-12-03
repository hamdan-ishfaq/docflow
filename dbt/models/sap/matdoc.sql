-- MATDOC: material document. In S/4HANA this single table replaces MKPF/MSEG
-- (which remain as compatibility views). Movement type 101 = goods receipt for
-- a purchase order, 102 = its reversal.
select
    e.event_id                   as mblnr,
    1                            as zeile,
    extract(year from e.event_ts)::int as mjahr,
    case e.event_class when 'gr' then '101' else '102' end as bwart,
    p.ebeln,
    p.ebelp,
    h.bukrs,
    h.lifnr,
    e.event_ts::date             as budat,
    e.user_id                    as usnam
from {{ ref('stg_p2p_events') }} e
join {{ ref('ekpo') }} p using (case_id)
join {{ ref('ekko') }} h on h.ebeln = p.ebeln
where e.event_class in ('gr', 'gr_cancel')
