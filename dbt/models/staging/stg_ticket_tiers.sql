select id as ticket_tier_id, event_id, name as tier_name,
       price_cents, total_quantity
from {{ source('bookit','ticket_tiers') }}
