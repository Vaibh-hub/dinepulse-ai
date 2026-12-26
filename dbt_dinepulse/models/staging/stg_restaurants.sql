with source as (
    select * from {{ source('bronze', 'raw_restaurants') }}
),
deduped as (
    select
        trim(restaurant_id) as restaurant_id,
        trim(restaurant_name) as restaurant_name,
        trim(cuisine_type) as cuisine_type,
        trim(city_id) as city_id,
        trim(price_tier) as price_tier,
        avg_prep_mins::number(6, 2) as avg_prep_mins,
        coalesce(is_cloud_kitchen, false) as is_cloud_kitchen,
        onboarded_date::date as onboarded_date,
        coalesce(is_active, false) as is_active,
        _source_file,
        _ingested_at,
        row_number() over (partition by trim(restaurant_id) order by _ingested_at desc) as rn
    from source
    where restaurant_id is not null
)
select
    restaurant_id,
    restaurant_name,
    cuisine_type,
    city_id,
    price_tier,
    avg_prep_mins,
    is_cloud_kitchen,
    onboarded_date,
    is_active,
    _source_file,
    _ingested_at
from deduped
where rn = 1
