select
    m.menu_item_id,
    m.restaurant_id,
    r.restaurant_name,
    r.cuisine_type,
    m.item_name,
    m.category,
    m.price_usd,
    m.is_veg,
    m.is_available,
    m._ingested_at as last_synced_at
from {{ ref('stg_menu_items') }} m
left join {{ ref('stg_restaurants') }} r
    on m.restaurant_id = r.restaurant_id
