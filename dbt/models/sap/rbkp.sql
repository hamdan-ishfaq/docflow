-- RBKP: supplier invoice header (MIRO), including subsequent debits and
-- reversals (MR8M). One invoice per event: the log does not link a reversal
-- to the invoice it reverses, so is_reversal marks it instead of STBLG.
select
    e.event_id                   as belnr,
    extract(year from e.event_ts)::int as gjahr,
    h.bukrs,
    h.lifnr,
    'RE'                         as blart,
    e.event_ts::date             as budat,
    e.user_id                    as usnam,
    e.event_class in ('subsequent_ir', 'subsequent_ir_cancel') as is_subsequent_debit,
    e.event_class like '%cancel' as is_reversal
from {{ ref('stg_p2p_events') }} e
join {{ ref('ekpo') }} p using (case_id)
join {{ ref('ekko') }} h on h.ebeln = p.ebeln
where e.event_class in ('ir', 'ir_cancel', 'subsequent_ir', 'subsequent_ir_cancel')
