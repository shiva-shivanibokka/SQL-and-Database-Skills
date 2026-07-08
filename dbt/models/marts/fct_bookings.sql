select b.booking_id, b.booking_date, b.user_id,
       t.event_id, e.event_name,
       b.quantity, b.quantity * t.price_cents as revenue_cents
from {{ ref('stg_bookings') }} b
join {{ ref('stg_ticket_tiers') }} t on t.ticket_tier_id = b.ticket_tier_id
join {{ ref('stg_events') }} e on e.event_id = t.event_id
