select
    c.customer_id,
    c.full_name,
    c.city_id,
    ci.city_name,
    ci.state,
    ci.delivery_zone_tier,
    c.signup_date,
    datediff('day', c.signup_date, current_date()) as tenure_days,
    c.loyalty_tier,
    c.is_active,
    c._ingested_at as last_synced_at
from {{ ref('stg_customers') }} c
left join {{ ref('stg_cities') }} ci
    on c.city_id = ci.city_id
