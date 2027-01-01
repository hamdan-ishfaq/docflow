-- EKBE: purchase order history. One row per goods receipt, invoice receipt,
-- subsequent debit or reversal of either.
--   VGABE 1 = goods receipt, 2 = invoice receipt, 3 = subsequent debit
--   SHKZG S = posting,       H = reversal
-- WRBTR holds the document amount only when the item records amounts per
-- document (value_basis = 'document'); otherwise it is null.
select
    e.event_id                   as belnr,
    p.ebeln,
    p.ebelp,
    case
        when e.event_class in ('gr', 'gr_cancel') then '1'
        when e.event_class in ('ir', 'ir_cancel') then '2'
        else '3'
    end                          as vgabe,
    case
        when e.event_class in ('gr', 'gr_cancel') then 'E'
        when e.event_class in ('ir', 'ir_cancel') then 'Q'
        else 'N'
    end                          as bewtp,
    case when e.event_class like '%cancel' then 'H' else 'S' end as shkzg,
    e.event_ts::date             as budat,
    e.event_ts                   as posted_at,
    e.user_id                    as ernam,
    case when p.value_basis = 'document' then e.net_worth_eur end as wrbtr,
    e.event_class
from {{ ref('stg_p2p_events') }} e
join {{ ref('ekpo') }} p using (case_id)
where e.event_class in ('gr', 'gr_cancel', 'ir', 'ir_cancel',
                        'subsequent_ir', 'subsequent_ir_cancel')
