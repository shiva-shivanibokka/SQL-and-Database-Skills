with daily as (
    select event_id, event_name, booking_date,
           sum(revenue_cents) as day_revenue_cents
    from {{ ref('fct_bookings') }}
    group by 1,2,3
)
select event_id, event_name, booking_date, day_revenue_cents,
       sum(day_revenue_cents) over (
           partition by event_id order by booking_date
           rows between unbounded preceding and current row
       ) as running_revenue_cents
from daily
