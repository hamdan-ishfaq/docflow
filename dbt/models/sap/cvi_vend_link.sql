-- CVI_VEND_LINK: Business Partner to vendor link maintained by CVI.
select partner, partner as vendor
from {{ ref('but000') }}
