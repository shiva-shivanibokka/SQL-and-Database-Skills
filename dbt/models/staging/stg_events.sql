select id as event_id, name as event_name, venue, starts_at
from {{ source('bookit','events') }}
