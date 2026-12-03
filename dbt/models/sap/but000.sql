-- BUT000: Business Partner, the leading object for vendors in S/4HANA.
-- Migration choice: BP numbers equal vendor numbers (same number range), the
-- simplest CVI setup. BU_TYPE 2 = organisation.
select distinct
    vendor                       as partner,
    '2'                          as bu_type,
    vendor_name                  as name_org1
from {{ ref('stg_p2p_cases') }}
