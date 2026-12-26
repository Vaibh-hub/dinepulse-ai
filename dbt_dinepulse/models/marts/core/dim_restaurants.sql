with menu_stats as (
    select
        restaurant_id,
        count(*) as total_menu_items,
        sum(iff(is_available, 1, 0)) as available_menu_items,
        round(avg(price_usd), 2) as avg_menu_price_usd,
        round(avg(iff(is_veg, 1, 0)) * 100, 1) as veg_item_pct
    from {{ ref('stg_menu_items') }}
    group by 1
)
select
    r.restaurant_id,
    r.restaurant_name,
    r.cuisine_type,
    r.city_id,
    ci.city_name,
    ci.state,
    r.price_tier,
    r.avg_prep_mins,
    r.is_cloud_kitchen,
    r.onboarded_date,
    r.is_active,
    coalesce(m.total_menu_items, 0) as total_menu_items,
    coalesce(m.available_menu_items, 0) as available_menu_items,
    m.avg_menu_price_usd,
    m.veg_item_pct,
    r._ingested_at as last_synced_at
from {{ ref('stg_restaurants') }} r
left join {{ ref('stg_cities') }} ci
    on r.city_id = ci.city_id
left join menu_stats m
    on r.restaurant_id = m.restaurant_id
