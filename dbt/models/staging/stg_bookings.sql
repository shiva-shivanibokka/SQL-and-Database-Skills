select id as booking_id, user_id, ticket_tier_id, quantity, status,
       created_at::date as booking_date, created_at
from {{ source('bookit','bookings') }}
where status = 'confirmed'
