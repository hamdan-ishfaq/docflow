-- Document flow across processes, modelled on SD's VBFA: each row links a
-- preceding document to a subsequent one. For P2P the preceding document is the
-- PO item and the subsequent documents are its GRs, invoices and clearings.
select
    'P2P'                        as process,
    'PO_ITEM'                    as vbtyp_v,
    p.ebeln || '_' || p.ebelp    as vbelv,
    case
        when e.event_class in ('gr', 'gr_cancel') then 'MATDOC'
        when e.event_class = 'clear' then 'CLEARING'
        else 'INVOICE'
    end                          as vbtyp_n,
    e.event_id::varchar          as vbeln,
    e.event_ts                   as erdat
from {{ ref('stg_p2p_events') }} e
join {{ ref('ekpo') }} p using (case_id)
where e.event_class in ('gr', 'gr_cancel', 'ir', 'ir_cancel',
                        'subsequent_ir', 'subsequent_ir_cancel', 'clear')
