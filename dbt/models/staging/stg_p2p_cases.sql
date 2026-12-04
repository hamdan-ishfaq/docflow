-- One row per purchase-order item. Case attributes renamed, nothing dropped.
select
    case_id,
    purchasing_document,
    item,
    item_type,
    item_category                as match_flow,
    gr_based_iv,
    goods_receipt                as gr_expected,
    document_type,
    doc_category_name,
    company,
    vendor,
    vendor_name,
    spend_classification,
    spend_area,
    sub_spend_area,
    source_system
from {{ source('raw', 'raw_p2p_cases') }}
