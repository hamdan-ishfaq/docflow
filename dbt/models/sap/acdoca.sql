-- ACDOCA (lite): universal journal line for the vendor open item, cleared by the
-- payment run (F110). The log records the clearing event per PO item, not which
-- invoice it cleared, so the line references the PO item.
select
    '0L'                         as rldnr,
    h.bukrs                      as rbukrs,
    extract(year from e.event_ts)::int as gjahr,
    e.event_id                   as belnr,
    'K'                          as koart,   -- K = vendor
    h.lifnr,
    p.ebeln,
    p.ebelp,
    e.event_id                   as augbl,
    e.event_ts::date             as augdt
from {{ ref('stg_p2p_events') }} e
join {{ ref('ekpo') }} p using (case_id)
join {{ ref('ekko') }} h on h.ebeln = p.ebeln
where e.event_class = 'clear'
