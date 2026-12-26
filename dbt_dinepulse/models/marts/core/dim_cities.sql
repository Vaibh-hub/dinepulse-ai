select
    city_id,
    city_name,
    state,
    country,
    timezone,
    delivery_zone_tier,
    population_band,
    _ingested_at as last_synced_at
from {{ ref('stg_cities') }}
