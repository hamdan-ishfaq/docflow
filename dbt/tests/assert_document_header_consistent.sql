-- A purchasing document has one company code, vendor and document type across
-- its items, otherwise EKKO would hide a conflict behind any_value().
select purchasing_document
from {{ ref('stg_p2p_cases') }}
group by purchasing_document
having count(distinct company) > 1
    or count(distinct vendor) > 1
    or count(distinct document_type) > 1
