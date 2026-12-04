-- EKKO: purchasing document header, one row per purchasing document.
-- Header values come from the document's items; the tests check that company,
-- vendor and document type are the same across a document's items.
with items as (
    select c.*, i.created_at, i.created_by
    from {{ ref('stg_p2p_cases') }} c
    join {{ ref('stg_p2p_items') }} i using (case_id)
)

select
    purchasing_document          as ebeln,
    any_value(company)           as bukrs,
    any_value(document_type)     as bsart,
    'F'                          as bstyp,   -- F = purchase order
    any_value(vendor)            as lifnr,
    min(created_at)::date        as aedat,
    arg_min(created_by, created_at) as ernam,
    count(*)                     as item_count
from items
group by purchasing_document
