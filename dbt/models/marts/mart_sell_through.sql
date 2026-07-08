select t.event_id, e.event_name, t.tier_name, t.total_quantity,
       coalesce(sum(b.quantity),0) as sold,
       round(100.0 * coalesce(sum(b.quantity),0) / nullif(t.total_quantity,0), 1)
         as sell_through_pct
from {{ ref('stg_ticket_tiers') }} t
join {{ ref('stg_events') }} e on e.event_id = t.event_id
left join {{ ref('stg_bookings') }} b on b.ticket_tier_id = t.ticket_tier_id
group by 1,2,3,4
