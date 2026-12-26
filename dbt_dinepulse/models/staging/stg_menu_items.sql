with source as (
    select * from {{ source('bronze', 'raw_menu_items') }}
),
deduped as (
    select
        trim(menu_item_id) as menu_item_id,
        trim(restaurant_id) as restaurant_id,
        trim(item_name) as item_name,
        trim(category) as category,
        price_usd::number(10, 2) as price_usd,
        coalesce(is_veg, false) as is_veg,
        coalesce(is_available, false) as is_available,
        _source_file,
        _ingested_at,
        row_number() over (partition by trim(menu_item_id) order by _ingested_at desc) as rn
    from source
    where menu_item_id is not null
)
select
    menu_item_id,
    restaurant_id,
    item_name,
    category,
    price_usd,
    is_veg,
    is_available,
    _source_file,
    _ingested_at
from deduped
where rn = 1
