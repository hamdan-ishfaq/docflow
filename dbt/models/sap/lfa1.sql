-- LFA1: vendor master. Still a table in S/4HANA, kept in sync with the
-- Business Partner through Customer-Vendor Integration (CVI).
select partner as lifnr, name_org1 as name1
from {{ ref('but000') }}
