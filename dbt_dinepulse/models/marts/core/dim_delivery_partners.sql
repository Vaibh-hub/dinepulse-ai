select
    p.partner_id,
    p.full_name,
    p.city_id,
    ci.city_name,
    p.vehicle_type,
    p.joined_date,
    p.rating_baseline,
    p.is_active,
    p._ingested_at as last_synced_at
from {{ ref('stg_delivery_partners') }} p
left join {{ ref('stg_cities') }} ci
    on p.city_id = ci.city_id
